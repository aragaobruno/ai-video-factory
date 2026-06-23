import os
import json
import asyncio
import datetime
import re
import random
import requests
import shutil
import time
from pathlib import Path
from typing import List, Optional
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException, BackgroundTasks, File, UploadFile, Form
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from loguru import logger

# Importar o agente influenciador de IA
import agents.influencer_agent as influencer_agent

# Importar conexões do banco de dados
from database import get_db_connection, init_db, DB_PATH

# Criar aplicativo FastAPI
app = FastAPI(title="AutoFactory API", version="1.0.0")

# Habilitar CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_headers=["*"],
    allow_methods=["*"],
)

# Garantir inicialização do banco de dados e do scheduler ao iniciar o servidor
@app.on_event("startup")
async def startup_event():
    init_db()
    asyncio.create_task(scheduler_loop())

# Montar pasta de outputs de vídeo para servir via HTTP
OUTPUT_DIR = Path(__file__).resolve().parent.parent / "output_test"
OUTPUT_DIR.mkdir(exist_ok=True)
app.mount("/videos", StaticFiles(directory=str(OUTPUT_DIR)), name="videos")

# Modelos Pydantic para Validação
class ProfileSchema(BaseModel):
    name: str
    system_prompt: Optional[str] = ""
    voice_name: Optional[str] = "pf_dora"
    font_color: Optional[str] = "#FFFF00"
    font_size: Optional[int] = 46
    schedule_interval: Optional[int] = 24
    publish_tiktok: Optional[bool] = False
    publish_instagram: Optional[bool] = False
    publish_youtube: Optional[bool] = False
    video_style: Optional[str] = "slideshow"
    influencer_avatar_id: Optional[int] = None
    product_image_path: Optional[str] = ""

class TaskTriggerSchema(BaseModel):
    profile_id: int
    theme: str

# Gerenciador de conexões WebSocket para Dashboard Live Stream
class ConnectionManager:
    def __init__(self):
        self.active_connections: List[WebSocket] = []

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)
        logger.info(f"Nova conexão WebSocket ativa. Total: {len(self.active_connections)}")

    def disconnect(self, websocket: WebSocket):
        self.active_connections.remove(websocket)
        logger.info(f"Conexão WebSocket encerrada. Restantes: {len(self.active_connections)}")

    async def broadcast(self, message: dict):
        for connection in self.active_connections:
            try:
                await connection.send_json(message)
            except Exception:
                # Conexão quebrada, remove depois
                pass

ws_manager = ConnectionManager()

# WebSocket Endpoint para Logs dos Agentes em tempo real
@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await ws_manager.connect(websocket)
    try:
        while True:
            # Mantém a conexão aberta e recebe mensagens se necessário
            data = await websocket.receive_text()
            # O cliente pode enviar mensagens de ping/pong
    except WebSocketDisconnect:
        ws_manager.disconnect(websocket)

# Helper para Logar Ações dos Agentes no DB e WebSocket
async def log_agent_action(task_id: int, agent_name: str, message: str, level: str = "INFO"):
    logger.info(f"[{agent_name}] Task {task_id}: {message}")
    
    # Salvar no Banco
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO agent_logs (task_id, agent_name, message, level) VALUES (?, ?, ?, ?)",
        (task_id, agent_name, message, level)
    )
    conn.commit()
    conn.close()

    # Transmitir via WebSocket
    await ws_manager.broadcast({
        "type": "log",
        "task_id": task_id,
        "agent_name": agent_name,
        "message": message,
        "level": level
    })

# GPU LOCK GLOBAL (Evita OOM com concorrência no ComfyUI/Whisper)
gpu_lock = asyncio.Lock()

# ----------------- ROTAS DE PERFIS (NICHOS) -----------------

@app.get("/api/profiles")
def get_profiles():
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM profiles ORDER BY created_at DESC")
    rows = cursor.fetchall()
    conn.close()
    return [dict(r) for r in rows]

@app.post("/api/profiles")
def create_profile(profile: ProfileSchema):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO profiles (
            name, system_prompt, voice_name, font_color, font_size, 
            schedule_interval, publish_tiktok, publish_instagram, publish_youtube,
            video_style, influencer_avatar_id, product_image_path
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        profile.name, profile.system_prompt, profile.voice_name, profile.font_color,
        profile.font_size, profile.schedule_interval, 
        1 if profile.publish_tiktok else 0,
        1 if profile.publish_instagram else 0,
        1 if profile.publish_youtube else 0,
        profile.video_style, profile.influencer_avatar_id, profile.product_image_path
    ))
    conn.commit()
    profile_id = cursor.lastrowid
    conn.close()
    return {"id": profile_id, "message": "Perfil criado com sucesso!"}

@app.put("/api/profiles/{profile_id}")
def update_profile(profile_id: int, profile: ProfileSchema):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        UPDATE profiles SET 
            name = ?, system_prompt = ?, voice_name = ?, font_color = ?, font_size = ?,
            schedule_interval = ?, publish_tiktok = ?, publish_instagram = ?, publish_youtube = ?,
            video_style = ?, influencer_avatar_id = ?, product_image_path = ?
        WHERE id = ?
    """, (
        profile.name, profile.system_prompt, profile.voice_name, profile.font_color,
        profile.font_size, profile.schedule_interval,
        1 if profile.publish_tiktok else 0,
        1 if profile.publish_instagram else 0,
        1 if profile.publish_youtube else 0,
        profile.video_style, profile.influencer_avatar_id, profile.product_image_path,
        profile_id
    ))
    conn.commit()
    conn.close()
    return {"message": "Perfil atualizado com sucesso!"}

@app.delete("/api/profiles/{profile_id}")
def delete_profile(profile_id: int):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM profiles WHERE id = ?", (profile_id,))
    conn.commit()
    conn.close()
    return {"message": "Perfil deletado com sucesso!"}

# ----------------- ROTAS DE TAREFAS -----------------

@app.get("/api/tasks")
def get_tasks():
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT t.*, p.name as profile_name 
        FROM tasks t 
        JOIN profiles p ON t.profile_id = p.id 
        ORDER BY t.created_at DESC
    """)
    rows = cursor.fetchall()
    conn.close()
    return [dict(r) for r in rows]

@app.get("/api/tasks/{task_id}/logs")
def get_task_logs(task_id: int):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM agent_logs WHERE task_id = ? ORDER BY timestamp ASC", (task_id,))
    rows = cursor.fetchall()
    conn.close()
    return [dict(r) for r in rows]

# Importação condicional do pipeline no background task
from pathlib import Path

async def trigger_n8n_notification(task_id: int, profile: dict, video_path: str, script_data: dict):
    """Dispara uma notificação para o n8n local para gerenciar posts manuais de TikTok/Instagram."""
    url = "http://localhost:5678/webhook/autofactory-notification"
    payload = {
        "task_id": task_id,
        "nicho": profile["name"],
        "titulo": script_data.get("titulo", "Novo Vídeo"),
        "roteiro": script_data.get("narracao_completa", ""),
        "video_path": video_path,
        "video_url": f"http://localhost:8000/videos/{os.path.basename(video_path)}",
        "tiktok_active": profile["publish_tiktok"] == 1,
        "instagram_active": profile["publish_instagram"] == 1
    }
    try:
        # Envia de forma não-bloqueante em background
        loop = asyncio.get_running_loop()
        await loop.run_in_executor(None, lambda: requests.post(url, json=payload, timeout=5))
        logger.info(f"Webhook de notificação n8n enviado para a tarefa {task_id}.")
    except Exception as e:
        logger.warning(f"n8n webhook não disponível na porta 5678: {e}")

async def run_pipeline_task(task_id: int, profile_id: int, theme: str):
    """Orquestra a geração do vídeo no background com logs e bloqueios de GPU."""
    try:
        # Atualizar status para writing
        conn = get_db_connection()
        conn.execute("UPDATE tasks SET status = 'writing' WHERE id = ?", (task_id,))
        conn.commit()
        
        # Obter dados do perfil
        profile = conn.execute("SELECT * FROM profiles WHERE id = ?", (profile_id,)).fetchone()
        conn.close()
        
        if not profile:
            raise Exception("Perfil não encontrado.")

        profile_dict = dict(profile)
        
        # 1. Agente Roteirista (Não exige GPU)
        await log_agent_action(task_id, "Roteirista", f"Iniciando escrita do roteiro para o tema '{theme}'...")
        
        # Importar dinamicamente as funções do pipeline
        import sys
        sys.path.append(str(Path(__file__).resolve().parent.parent))
        from test_pipeline import get_script_llm, generate_voice, generate_subtitles, generate_comfyui_image, build_video_moviepy
        
        script_data = get_script_llm(theme)
        if not script_data:
            raise Exception("Falha ao gerar roteiro.")
            
        await log_agent_action(task_id, "Roteirista", f"Roteiro gerado: '{script_data['titulo']}'")
        
        # Salvar o texto no banco
        conn = get_db_connection()
        conn.execute("UPDATE tasks SET script_text = ?, status = 'generating_assets' WHERE id = ?", (json.dumps(script_data), task_id))
        conn.commit()
        conn.close()

        # Configurar caminhos dos assets
        task_dir = OUTPUT_DIR / f"task_{task_id}"
        task_dir.mkdir(exist_ok=True)
        audio_path = str(task_dir / "narration.mp3")
        srt_path = str(task_dir / "subtitles.srt")
        video_path = str(task_dir / "video.mp4")
        
        # 2. Agente de Voz (Leve, mas faremos sob lock de segurança ou livre)
        await log_agent_action(task_id, "Voz", "Gerando arquivo de áudio com Kokoro-TTS...")
        # Atualizamos o script para usar a voz do perfil
        voice_name = profile_dict.get("voice_name", "pf_dora")
        
        # Modificar temporariamente a voz se necessário ou reescrever função tts local
        url = "http://localhost:8880/v1/audio/speech"
        payload = {
            "model": "kokoro",
            "input": script_data["narracao_completa"],
            "voice": voice_name,
            "response_format": "mp3",
            "speed": 1.0,
            "lang_code": "p"
        }
        res = requests.post(url, json=payload, timeout=60)
        res.raise_for_status()
        with open(audio_path, "wb") as f:
            f.write(res.content)
            
        await log_agent_action(task_id, "Voz", "Áudio gerado com sucesso.")

        # 3. Adquirir GPU LOCK para Whisper e ComfyUI (Evita OOM)
        await log_agent_action(task_id, "Sistema", "Aguardando liberação da GPU...")
        async with gpu_lock:
            await log_agent_action(task_id, "Sistema", "GPU liberada! Iniciando processamento gráfico.")
            
            # 3.1 Agente de Legenda (Whisper)
            await log_agent_action(task_id, "Legenda", "Transcrevendo áudio via Faster-Whisper...")
            if not generate_subtitles(audio_path, srt_path):
                raise Exception("Falha na transcrição.")
            await log_agent_action(task_id, "Legenda", "Legendas SRT sincronizadas.")
            
            # 3.2 Geração Visual (Slideshow ou UGC)
            video_style = profile_dict.get("video_style", "slideshow")
            
            if video_style == "ugc_avatar":
                await log_agent_action(task_id, "Influenciador", "Iniciando pipeline UGC para apresentadora de IA...")
                
                # Buscar a imagem mestre da apresentadora
                avatar_id = profile_dict.get("influencer_avatar_id")
                portrait_local_path = ""
                conn = get_db_connection()
                if avatar_id:
                    avatar_row = conn.execute("SELECT * FROM influencer_templates WHERE id = ?", (avatar_id,)).fetchone()
                    if avatar_row:
                        portrait_url = avatar_row["master_image_path"]
                        if portrait_url.startswith("/videos/"):
                            portrait_local_path = str(OUTPUT_DIR / portrait_url.replace("/videos/", ""))
                        else:
                            portrait_local_path = portrait_url
                conn.close()
                
                # Se não encontrar, tenta criar uma a partir do prompt do perfil
                if not portrait_local_path or not os.path.exists(portrait_local_path):
                    await log_agent_action(task_id, "Influenciador", "Gerando retrato da apresentadora a partir do prompt do perfil...")
                    portraits_dir = OUTPUT_DIR / "portraits"
                    portraits_dir.mkdir(exist_ok=True)
                    portrait_local_path = str(portraits_dir / f"portrait_profile_{profile_id}.png")
                    
                    desc = profile_dict.get("system_prompt", "young Brazilian woman influencer")
                    success_portrait = influencer_agent.generate_portrait(desc, "", portrait_local_path)
                    if not success_portrait:
                        portrait_local_path = ""
                
                product_local_path = ""
                prod_path = profile_dict.get("product_image_path")
                if prod_path:
                    if prod_path.startswith("/videos/"):
                        product_local_path = str(OUTPUT_DIR / prod_path.replace("/videos/", ""))
                    else:
                        product_local_path = prod_path

                await log_agent_action(task_id, "Influenciador", "Compilando vídeo UGC...")
                conn = get_db_connection()
                conn.execute("UPDATE tasks SET status = 'compiling' WHERE id = ?", (task_id,))
                conn.commit()
                conn.close()
                
                success = influencer_agent.generate_video_ugc(
                    portrait_path=portrait_local_path,
                    product_path=product_local_path,
                    audio_path=audio_path,
                    srt_path=srt_path,
                    output_video_path=video_path,
                    visual_prompt=theme
                )
                if not success:
                    raise Exception("Falha na geração do vídeo UGC.")
                await log_agent_action(task_id, "Influenciador", "Vídeo UGC compilado com sucesso.")
            else:
                # Slideshow Clássico
                await log_agent_action(task_id, "Arte", "Iniciando geração de imagens via ComfyUI local...")
                image_paths = []
                for cena in script_data["cenas"]:
                    img_file = task_dir / f"scene_{cena['id']}.png"
                    prompt = cena["prompt_imagem"]
                    negative = cena["negativo_imagem"]
                    
                    await log_agent_action(task_id, "Arte", f"Gerando imagem da cena {cena['id']}...")
                    if generate_comfyui_image(prompt, negative, str(img_file)):
                        image_paths.append(img_file)
                    else:
                        raise Exception(f"Falha ao gerar imagem da cena {cena['id']}.")
                
                await log_agent_action(task_id, "Arte", f"Todas as {len(image_paths)} imagens geradas com sucesso.")
                
                # Liberamos GPU lock antes do MoviePy no slideshow
                await log_agent_action(task_id, "Sistema", "GPU liberada de volta para fila.")
                
                # 4. Agente Editor (Montagem de Vídeo Slideshow)
                await log_agent_action(task_id, "Editor", "Renderizando vídeo final slideshow (MoviePy)...")
                conn = get_db_connection()
                conn.execute("UPDATE tasks SET status = 'compiling' WHERE id = ?", (task_id,))
                conn.commit()
                conn.close()
                
                build_video_moviepy(audio_path, image_paths, srt_path, video_path)
        
        # Copiar arquivo de vídeo final para a pasta estática com nome limpo
        final_dest = OUTPUT_DIR / f"final_nicho_{profile_id}_task_{task_id}.mp4"
        import shutil
        shutil.copy2(video_path, str(final_dest))
        
        # Atualizar banco com sucesso
        conn = get_db_connection()
        conn.execute(
            "UPDATE tasks SET status = 'completed', video_path = ? WHERE id = ?", 
            (f"/videos/{final_dest.name}", task_id)
        )
        conn.commit()
        conn.close()
        
        await log_agent_action(task_id, "Editor", "Vídeo renderizado e salvo na biblioteca.")
        
        # 5. Agente de Publicação (Fase 4: Publicador real + backup)
        await log_agent_action(task_id, "Publicador", "Analisando canais de distribuição do perfil...")
        publish_res = {}
        
        # 5.1 YouTube Shorts
        if profile_dict.get("publish_youtube"):
            await log_agent_action(task_id, "Publicador", "Iniciando upload para o YouTube Shorts...")
            from agents.publisher_agent import upload_shorts
            
            # Executar upload no executor assíncrono para não-bloqueio com profile_id
            loop = asyncio.get_running_loop()
            up_res = await loop.run_in_executor(
                None, 
                lambda: upload_shorts(
                    str(final_dest), 
                    script_data.get("titulo", theme), 
                    script_data.get("narracao_completa", ""),
                    profile_id=profile_id
                )
            )
            
            if up_res.get("success"):
                publish_res["YouTube Shorts"] = "success"
                await log_agent_action(task_id, "Publicador", f"✅ Vídeo publicado no YouTube! ID: {up_res['video_id']}")
            else:
                publish_res["YouTube Shorts"] = f"failed: {up_res.get('error')}"
                await log_agent_action(task_id, "Publicador", f"⚠️ Falha no YouTube upload: {up_res.get('error')}")

        # 5.2 TikTok & Instagram (Fase 5: Notificação / n8n backup)
        if profile_dict.get("publish_tiktok"):
            publish_res["TikTok"] = "ready_for_manual_post"
        if profile_dict.get("publish_instagram"):
            publish_res["Instagram Reels"] = "ready_for_manual_post"
            
        if publish_res:
            conn = get_db_connection()
            conn.execute("UPDATE tasks SET publish_status = ? WHERE id = ?", (json.dumps(publish_res), task_id))
            conn.commit()
            conn.close()
            
            # Disparar webhook do n8n para notificações de postagem se ativado
            asyncio.create_task(trigger_n8n_notification(task_id, profile_dict, str(final_dest), script_data))
            await log_agent_action(task_id, "Publicador", "Publicação concluída para os canais ativados!")
        else:
            await log_agent_action(task_id, "Publicador", "Nenhuma rede social ativada no perfil. Vídeo apenas guardado localmente.")

        # Notificar dashboard de sucesso final
        await ws_manager.broadcast({
            "type": "task_completed",
            "task_id": task_id,
            "video_url": f"/videos/{final_dest.name}"
        })

    except Exception as e:
        logger.exception("Falha no pipeline do background:")
        # Atualizar banco com falha
        conn = get_db_connection()
        conn.execute("UPDATE tasks SET status = 'failed' WHERE id = ?", (task_id,))
        conn.commit()
        conn.close()
        await log_agent_action(task_id, "Sistema", f"ERRO CRÍTICO no pipeline: {str(e)}", "ERROR")
        
        await ws_manager.broadcast({
            "type": "task_failed",
            "task_id": task_id,
            "error": str(e)
        })

@app.post("/api/tasks/generate")
def trigger_generation(data: TaskTriggerSchema, background_tasks: BackgroundTasks):
    """Trigga a geração automática de vídeo para um nicho em background."""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Criar registro de tarefa pendente
    cursor.execute(
        "INSERT INTO tasks (profile_id, theme, status) VALUES (?, ?, 'pending')",
        (data.profile_id, data.theme)
    )
    conn.commit()
    task_id = cursor.lastrowid
    conn.close()
    
    # Adicionar tarefa para processar no background threadpool do FastAPI
    background_tasks.add_task(run_pipeline_task, task_id, data.profile_id, data.theme)
    
    return {
        "task_id": task_id,
        "status": "pending",
        "message": "Fila iniciada em segundo plano com sucesso!"
    }

# ----------------- ROTAS DO ESTÚDIO UGC MANUAL & ISOLADO -----------------

@app.get("/api/influencers")
def get_influencers():
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM influencer_templates ORDER BY id ASC")
    rows = cursor.fetchall()
    conn.close()
    return [dict(r) for r in rows]

class PortraitRequest(BaseModel):
    prompt: str
    negative_prompt: Optional[str] = ""

@app.post("/api/ugc/generate_portrait")
async def api_generate_portrait(req: PortraitRequest):
    """
    Etapa 1: Gera o retrato da apresentadora via ComfyUI
    """
    portraits_dir = OUTPUT_DIR / "portraits"
    portraits_dir.mkdir(parents=True, exist_ok=True)
    
    filename = f"portrait_{int(time.time())}.png"
    filepath = portraits_dir / filename
    
    logger.info("Adquirindo GPU lock para geração de retrato manual...")
    async with gpu_lock:
        success = influencer_agent.generate_portrait(req.prompt, req.negative_prompt, str(filepath))
        
    if not success:
        raise HTTPException(status_code=500, detail="Falha ao gerar retrato no ComfyUI.")
        
    return {
        "success": True,
        "portrait_url": f"/videos/portraits/{filename}",
        "portrait_path": str(filepath)
    }

@app.post("/api/upload_product")
def api_upload_product(file: UploadFile = File(...)):
    uploads_dir = OUTPUT_DIR / "uploads"
    uploads_dir.mkdir(parents=True, exist_ok=True)
    ext = os.path.splitext(file.filename)[1]
    filename = f"prod_{int(time.time())}_{random.randint(100, 999)}{ext}"
    filepath = uploads_dir / filename
    with open(filepath, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)
    return {"success": True, "url": f"/videos/uploads/{filename}"}

@app.post("/api/ugc/generate_video_manual")
async def api_generate_video_manual(
    background_tasks: BackgroundTasks,
    portrait_url: str = Form(...),
    script_text: str = Form(...),
    visual_prompt: str = Form(""),
    product_file: Optional[UploadFile] = File(None)
):
    """
    Etapa 2: Mescla apresentadora com o produto, áudio do Kokoro e faz a compilação
    """
    product_path = ""
    if product_file:
        uploads_dir = OUTPUT_DIR / "uploads"
        uploads_dir.mkdir(parents=True, exist_ok=True)
        ext = os.path.splitext(product_file.filename)[1]
        prod_filename = f"product_{int(time.time())}{ext}"
        product_path = str(uploads_dir / prod_filename)
        
        with open(product_path, "wb") as buffer:
            shutil.copyfileobj(product_file.file, buffer)
            
    import base64
    from urllib.parse import urlparse
    
    # 1. Se for Base64 (upload direto do frontend sem endpoint intermediário)
    if portrait_url.startswith("data:image/"):
        try:
            header, encoded = portrait_url.split(",", 1)
            data = base64.b64decode(encoded)
            ext = ".png"
            if "jpeg" in header or "jpg" in header:
                ext = ".jpg"
            portraits_dir = OUTPUT_DIR / "portraits"
            portraits_dir.mkdir(parents=True, exist_ok=True)
            filename = f"portrait_upload_{int(time.time())}{ext}"
            portrait_local_path = str(portraits_dir / filename)
            with open(portrait_local_path, "wb") as f:
                f.write(data)
            logger.info(f"Retrato Base64 decodificado e salvo localmente em: {portrait_local_path}")
        except Exception as e:
            raise HTTPException(status_code=400, detail=f"Erro ao decodificar imagem Base64 da apresentadora: {str(e)}")
            
    # 2. Se for uma URL HTTP ou caminho local
    else:
        clean_url = portrait_url
        if "://" in clean_url:
            parsed = urlparse(clean_url)
            clean_url = parsed.path
            
        if clean_url.startswith("/videos/"):
            rel_path = clean_url.replace("/videos/", "")
            portrait_local_path = str(OUTPUT_DIR / rel_path)
        else:
            portrait_local_path = clean_url
            
    # 3. Verificação de existência no disco físico
    if not os.path.exists(portrait_local_path):
        basename = os.path.basename(portrait_url)
        alt_path_portraits = OUTPUT_DIR / "portraits" / basename
        alt_path_templates = OUTPUT_DIR / "templates" / basename
        if alt_path_portraits.exists():
            portrait_local_path = str(alt_path_portraits)
        elif alt_path_templates.exists():
            portrait_local_path = str(alt_path_templates)
        else:
            raise HTTPException(status_code=400, detail=f"Imagem da apresentadora não encontrada no disco: {portrait_local_path}")

    # Criar tarefa manual (Profile ID = 0 indica tarefa manual/independente)
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO tasks (profile_id, theme, status) VALUES (0, ?, 'pending')",
        (f"Manual UGC: {visual_prompt[:30]}" if visual_prompt else "Manual UGC Video",)
    )
    conn.commit()
    task_id = cursor.lastrowid
    conn.close()
    
    # Iniciar pipeline assíncrono
    background_tasks.add_task(
        run_manual_ugc_pipeline, 
        task_id, 
        portrait_local_path, 
        product_path, 
        script_text, 
        visual_prompt
    )
    
    return {
        "success": True,
        "task_id": task_id,
        "message": "Geração do vídeo UGC manual adicionada à fila."
    }

async def run_manual_ugc_pipeline(
    task_id: int, 
    portrait_path: str, 
    product_path: str, 
    script_text: str, 
    visual_prompt: str
):
    try:
        conn = get_db_connection()
        conn.execute("UPDATE tasks SET status = 'writing' WHERE id = ?", (task_id,))
        conn.commit()
        conn.close()
        
        await log_agent_action(task_id, "Roteirista", "Fala e inputs UGC manuais recebidos.")
        
        task_dir = OUTPUT_DIR / f"task_{task_id}"
        task_dir.mkdir(parents=True, exist_ok=True)
        audio_path = str(task_dir / "narration.mp3")
        srt_path = str(task_dir / "subtitles.srt")
        video_path = str(task_dir / "video.mp4")
        
        # 1. Kokoro TTS
        await log_agent_action(task_id, "Voz", "Gerando fala com Kokoro-TTS...")
        url = "http://localhost:8880/v1/audio/speech"
        payload = {
            "model": "kokoro",
            "input": script_text,
            "voice": "pf_dora",
            "response_format": "mp3",
            "speed": 1.0,
            "lang_code": "p"
        }
        res = requests.post(url, json=payload, timeout=60)
        res.raise_for_status()
        with open(audio_path, "wb") as f:
            f.write(res.content)
        await log_agent_action(task_id, "Voz", "Fala gerada com sucesso.")
        
        # 2. GPU LOCK para Whisper e renderização UGC
        await log_agent_action(task_id, "Sistema", "Aguardando liberação da GPU...")
        async with gpu_lock:
            await log_agent_action(task_id, "Sistema", "GPU liberada! Transcrevendo legenda...")
            
            # Legendas
            import sys
            sys.path.append(str(Path(__file__).resolve().parent.parent))
            from test_pipeline import generate_subtitles
            if not generate_subtitles(audio_path, srt_path):
                raise Exception("Falha na transcrição SRT.")
            await log_agent_action(task_id, "Legenda", "Legendas transcritas e sincronizadas.")
            
            # UGC Video
            await log_agent_action(task_id, "Influenciador", "Gerando vídeo do apresentador...")
            conn = get_db_connection()
            conn.execute("UPDATE tasks SET status = 'compiling' WHERE id = ?", (task_id,))
            conn.commit()
            conn.close()
            
            success = influencer_agent.generate_video_ugc(
                portrait_path=portrait_path,
                product_path=product_path,
                audio_path=audio_path,
                srt_path=srt_path,
                output_video_path=video_path,
                visual_prompt=visual_prompt
            )
            if not success:
                raise Exception("Falha na geração do vídeo UGC no influencer_agent.")
                
            await log_agent_action(task_id, "Influenciador", "Vídeo compilado.")
            
        await log_agent_action(task_id, "Sistema", "GPU liberada de volta para fila.")
        
        # Salvar vídeo final
        final_dest = OUTPUT_DIR / f"final_ugc_manual_task_{task_id}.mp4"
        shutil.copy2(video_path, str(final_dest))
        
        conn = get_db_connection()
        conn.execute(
            "UPDATE tasks SET status = 'completed', video_path = ? WHERE id = ?", 
            (f"/videos/{final_dest.name}", task_id)
        )
        conn.commit()
        conn.close()
        
        await log_agent_action(task_id, "Editor", "Vídeo manual finalizado com sucesso!")
        
        # Notificar via WebSocket
        await ws_manager.broadcast({
            "type": "task_completed",
            "task_id": task_id,
            "video_url": f"/videos/{final_dest.name}"
        })
        
    except Exception as e:
        logger.exception("Falha no pipeline manual:")
        conn = get_db_connection()
        conn.execute("UPDATE tasks SET status = 'failed' WHERE id = ?", (task_id,))
        conn.commit()
        conn.close()
        await log_agent_action(task_id, "Sistema", f"ERRO CRÍTICO no pipeline manual: {str(e)}", "ERROR")
        
        await ws_manager.broadcast({
            "type": "task_failed",
            "task_id": task_id,
            "error": str(e)
        })

@app.post("/api/profiles/{profile_id}/youtube/auth")
def authenticate_profile_youtube(profile_id: int):
    """
    Inicia o fluxo OAuth para vincular a conta do YouTube ao perfil.
    """
    from agents.publisher_agent import get_authenticated_service
    try:
        # Tenta autenticar (vai abrir o navegador local para autorizar)
        youtube = get_authenticated_service(profile_id)
        if youtube:
            return {"success": True, "message": "Conta do YouTube vinculada com sucesso!"}
        else:
            return {"success": False, "message": "Falha na autenticação (insira o client_secrets.json na pasta backend)"}
    except Exception as e:
        return {"success": False, "error": str(e)}

# ----------------- SCHEDULER & GERADOR DE TEMAS AUTOMÁTICOS -----------------

def generate_theme_from_llm(profile_name: str, system_prompt: str) -> str:
    """Gera um tema de vídeo curto via LLM (Gemini ou LM Studio) baseado no prompt do nicho."""
    prompt = f"Você é o Diretor de Criação do nicho '{profile_name}'. O conceito do canal é: {system_prompt}. Sugira um tema de vídeo interessante e muito curto (em uma única frase de no máximo 5 palavras) para criarmos hoje. Responda apenas com o tema, sem pontuações extras ou aspas."
    
    GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
    if GEMINI_API_KEY:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash:generateContent?key={GEMINI_API_KEY}"
        try:
            res = requests.post(url, json={"contents": [{"parts": [{"text": prompt}]}]}, timeout=15)
            res.raise_for_status()
            theme = res.json()["candidates"][0]["content"]["parts"][0]["text"].strip()
            theme = re.sub(r'["\'“”]', '', theme)
            return theme
        except Exception as e:
            logger.error(f"Erro ao gerar tema com Gemini no scheduler: {e}")
            
    # Fallback para LM Studio
    try:
        lm_studio_url = os.getenv("LM_STUDIO_URL", "http://192.168.101.17:1234/v1")
        url = f"{lm_studio_url}/chat/completions"
        res = requests.post(url, json={
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0.7
        }, timeout=15)
        res.raise_for_status()
        theme = res.json()["choices"][0]["message"]["content"].strip()
        theme = re.sub(r'["\'“”]', '', theme)
        return theme
    except Exception as e:
        logger.error(f"Erro ao gerar tema com LM Studio no scheduler: {e}")
        
    # Backup local estático se tudo falhar
    backups = [
        "Mistérios do Espaço Profundo",
        "A Arte de Ignorar Ofensas",
        "O Paradoxo de Fermi",
        "O Poder da Disciplina Diária",
        "Curiosidades sobre o Cérebro",
        "A Filosofia do Desapego",
        "Segredos das Estrelas Neutrons"
    ]
    return random.choice(backups)

async def scheduler_loop():
    """Loop que roda em segundo plano a cada 60 segundos verificando e disparando nichos."""
    await asyncio.sleep(5)  # Espera o servidor subir e as portas se acoplarem
    logger.info("Scheduler de Nichos iniciado em background.")
    
    while True:
        try:
            conn = get_db_connection()
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM profiles WHERE is_active = 1")
            profiles = cursor.fetchall()
            
            for profile in profiles:
                p_dict = dict(profile)
                p_id = p_dict["id"]
                interval_hours = p_dict["schedule_interval"]
                p_name = p_dict["name"]
                system_prompt = p_dict["system_prompt"]
                
                # Buscar última tarefa criada para este perfil
                cursor.execute(
                    "SELECT created_at, status FROM tasks WHERE profile_id = ? ORDER BY created_at DESC LIMIT 1",
                    (p_id,)
                )
                last_task = cursor.fetchone()
                
                trigger = False
                if not last_task:
                    logger.info(f"Nenhuma tarefa prévia encontrada para o nicho '{p_name}'. Disparando geração inicial...")
                    trigger = True
                else:
                    last_task = dict(last_task)
                    # Se já houver uma tarefa ativa rodando para este perfil, pula
                    if last_task["status"] in ["pending", "writing", "generating_assets", "compiling"]:
                        continue
                        
                    # Converter data do banco para datetime
                    last_time = datetime.datetime.strptime(last_task["created_at"], "%Y-%m-%d %H:%M:%S")
                    # SQLite data está em horário local/UTC relativo
                    elapsed_seconds = (datetime.datetime.now() - last_time).total_seconds()
                    
                    if elapsed_seconds >= (interval_hours * 3600):
                        logger.info(f"Intervalo de {interval_hours}h atingido para o nicho '{p_name}'. Disparando nova geração...")
                        trigger = True
                
                if trigger:
                    theme = generate_theme_from_llm(p_name, system_prompt)
                    logger.info(f"Tema automático gerado para o nicho '{p_name}': {theme}")
                    
                    # Criar registro no banco
                    cursor.execute(
                        "INSERT INTO tasks (profile_id, theme, status) VALUES (?, ?, 'pending')",
                        (p_id, theme)
                    )
                    conn.commit()
                    task_id = cursor.lastrowid
                    
                    # Disparar tarefa no event loop assíncrono
                    asyncio.create_task(run_pipeline_task(task_id, p_id, theme))
                    
            conn.close()
        except Exception as e:
            logger.error(f"Erro no loop do scheduler: {e}")
            
        await asyncio.sleep(60)  # Verificar a cada 1 minuto

# ----------------- INICIALIZAÇÃO DO SERVIDOR -----------------

if __name__ == "__main__":
    import uvicorn
    # Inicializa o banco antes de subir
    init_db()
    
    # Rodar servidor local na porta 8000
    uvicorn.run(app, host="0.0.0.0", port=8000)
