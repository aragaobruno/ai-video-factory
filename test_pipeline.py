import os
import re
import sys
import time
import random
import json
import requests
from pathlib import Path
from dotenv import load_dotenv
from loguru import logger

# Configurar diretório de trabalho e carregar variáveis de ambiente
ROOT_DIR = Path(__file__).resolve().parent
sys.path.append(str(ROOT_DIR))
load_dotenv(ROOT_DIR / ".env")

# Configurar logger
logger.remove()
logger.add(sys.stdout, format="<green>{time:YYYY-MM-DD HH:mm:ss}</green> | <level>{level:5}</level> | {message}", level="INFO")

# Configurações do Sistema
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
LM_STUDIO_URL = os.getenv("LM_STUDIO_URL", "http://localhost:1234/v1")
KOKORO_URL = os.getenv("KOKORO_URL", "http://localhost:8880/v1")
WHISPER_URL = os.getenv("WHISPER_URL", "http://localhost:9000/v1")
COMFYUI_URL = os.getenv("COMFYUI_URL", "http://localhost:8188")

# Nome do modelo padrão de checkpoint do ComfyUI
COMFYUI_CKPT = os.getenv("COMFYUI_CKPT", "realisticVisionV60B1_v51HyperVAE.safetensors")

# Caminho para fonte de legendas (busca de forma relativa se não definido no ambiente)
default_font = Path(__file__).resolve().parent.parent / "MoneyPrinterTurbo" / "resource" / "fonts" / "Charm-Bold.ttf"
FONT_PATH = os.getenv("FONT_PATH", str(default_font))

def get_script_llm(theme):
    """
    Gera o roteiro estruturado em JSON via Gemini API ou LM Studio.
    """
    prompt = f"""Você é um roteirista profissional de canais de curiosidades e vídeos curtos.
Crie um roteiro sobre o tema '{theme}' formatado estritamente como um único objeto JSON.
O texto do roteiro deve ser em Português.
Não inclua explicações antes ou depois do JSON. Não envolva o JSON em blocos de código markdown (como ```json).
O objeto JSON deve seguir este formato exato:
{{
  "titulo": "Título curto e chamativo sobre o tema",
  "narracao_completa": "Todo o texto corrido que será narrado de forma contínua pelo narrador, sem interrupções de nomes de cenas.",
  "cenas": [
    {{
      "id": 1,
      "inicio_seg": 0,
      "fim_seg": 8,
      "texto_legenda": "Frase resumida correspondente a esta cena para legenda",
      "prompt_imagem": "prompt descritivo em inglês para geração de imagem realista e cinemática correspondente à cena, ex: photorealistic, cinematic shot, 8k, detailed, dramatic lighting",
      "negativo_imagem": "blurry, low quality, distorted, cartoon, graphic, illustration, text, watermark"
    }},
    {{
      "id": 2,
      "inicio_seg": 8,
      "fim_seg": 15,
      "texto_legenda": "Frase resumida correspondente a esta cena seguinte",
      "prompt_imagem": "prompt descritivo em inglês da segunda cena",
      "negativo_imagem": "blurry, low quality, distorted, cartoon, graphic, illustration, text, watermark"
    }}
  ]
}}
Certifique-se de que a soma do tempo das cenas seja igual ao tempo de leitura da narração (aproximadamente 15 segundos no total para este teste, dividido em 2 ou 3 cenas)."""

    logger.info(f"Gerando roteiro para o tema: '{theme}'...")

    content = None
    if GEMINI_API_KEY:
        logger.info("Usando Gemini API (Google AI Studio) em nuvem...")
        url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash:generateContent?key={GEMINI_API_KEY}"
        headers = {"Content-Type": "application/json"}
        payload = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {
                "responseMimeType": "application/json"
            }
        }
        try:
            res = requests.post(url, headers=headers, json=payload, timeout=30)
            res.raise_for_status()
            content = res.json()["candidates"][0]["content"]["parts"][0]["text"]
        except Exception as e:
            logger.error(f"Erro ao chamar Gemini API: {e}")
            
    if not content:
        logger.info(f"Tentando LM Studio em {LM_STUDIO_URL}...")
        url = f"{LM_STUDIO_URL}/chat/completions"
        payload = {
            "messages": [
                {"role": "system", "content": "Você é um gerador de JSON estrito. Sempre responda apenas com JSON estruturado e válido."},
                {"role": "user", "content": prompt}
            ],
            "temperature": 0.7
        }
        try:
            res = requests.post(url, json=payload, timeout=45)
            res.raise_for_status()
            content = res.json()["choices"][0]["message"]["content"]
        except Exception as e:
            logger.error(f"Erro ao chamar LM Studio: {e}")

    if not content:
        logger.warning("Ambas as chamadas de LLM (Gemini e LM Studio) falharam. Usando roteiro local de backup para o teste...")
        return {
            "titulo": f"Curiosidades sobre {theme}",
            "narracao_completa": f"Você sabia que {theme} reserva segredos impressionantes? Cientistas do mundo todo estudam este assunto de perto para entender o futuro da humanidade.",
            "cenas": [
                {
                    "id": 1,
                    "inicio_seg": 0,
                    "fim_seg": 6,
                    "texto_legenda": f"Segredos impressionantes sobre {theme}.",
                    "prompt_imagem": f"photorealistic cinematic shot of {theme}, high details, 8k, dramatic lighting, sci-fi",
                    "negativo_imagem": "blurry, low quality, distorted, cartoon, graphic, illustration, text"
                },
                {
                    "id": 2,
                    "inicio_seg": 6,
                    "fim_seg": 12,
                    "texto_legenda": "Cientistas estudam este assunto de perto.",
                    "prompt_imagem": "scientists in high-tech laboratory analyzing data, holographic displays, cinematic, high detail",
                    "negativo_imagem": "blurry, low quality, distorted, cartoon, graphic, illustration, text"
                }
            ]
        }

    # Limpar qualquer markdown do texto de saída
    clean_content = content.strip()
    if clean_content.startswith("```json"):
        clean_content = clean_content[7:]
    if clean_content.endswith("```"):
        clean_content = clean_content[:-3]
    clean_content = clean_content.strip()

    try:
        data = json.loads(clean_content)
        logger.info("Roteiro JSON gerado e validado com sucesso!")
        logger.debug(json.dumps(data, indent=2))
        return data
    except Exception as e:
        logger.error(f"Falha ao parsear o roteiro como JSON. Resposta bruta: {content}")
        return None

def generate_voice(text, output_file):
    """
    Gera o áudio usando o kokoro-tts local (porta 8880).
    """
    logger.info(f"Enviando texto para Kokoro-TTS para gerar: {output_file}...")
    url = f"{KOKORO_URL}/audio/speech"
    payload = {
        "model": "kokoro",
        "input": text,
        "voice": "pf_dora",  # Voz feminina em português (PT-BR)
        "response_format": "mp3",
        "speed": 1.0,
        "lang_code": "p"
    }
    try:
        res = requests.post(url, json=payload, timeout=60)
        res.raise_for_status()
        with open(output_file, "wb") as f:
            f.write(res.content)
        logger.info("Áudio gerado com sucesso!")
        return True
    except Exception as e:
        logger.error(f"Erro ao gerar áudio com Kokoro-TTS: {e}")
        return False

def generate_subtitles(audio_path, output_srt):
    """
    Gera as legendas .srt usando o faster-whisper local (porta 9000).
    """
    logger.info(f"Enviando áudio para Faster-Whisper para transcrição em SRT...")
    url = f"{WHISPER_URL}/audio/transcriptions"
    
    try:
        with open(audio_path, "rb") as f:
            files = {"file": (os.path.basename(audio_path), f, "audio/mpeg")}
            data = {"response_format": "srt", "language": "pt"}
            res = requests.post(url, files=files, data=data, timeout=60)
            res.raise_for_status()
            
        srt_content = res.text
        with open(output_srt, "w", encoding="utf-8") as f:
            f.write(srt_content)
        logger.info(f"Legendas geradas com sucesso em: {output_srt}")
        return True
    except Exception as e:
        logger.error(f"Erro ao transcrever áudio com Faster-Whisper: {e}")
        return False

def generate_comfyui_image(prompt_text, negative_text, output_file):
    """
    Chama a API do Comfyui para gerar e salvar uma imagem.
    """
    logger.info(f"Gerando imagem no ComfyUI para o prompt: '{prompt_text[:50]}...'")
    
    seed = random.randint(100000, 999999)
    
    # Workflow API para Text-To-Image clássico com RealisticVision
    prompt_workflow = {
        "3": {
            "inputs": {
                "seed": seed,
                "steps": 20,
                "cfg": 6.5,
                "sampler_name": "dpmpp_2m",
                "scheduler": "karras",
                "denoise": 1.0,
                "model": ["4", 0],
                "positive": ["6", 0],
                "negative": ["7", 0],
                "latent_image": ["5", 0]
            },
            "class_type": "KSampler"
        },
        "4": {
            "inputs": {
                "ckpt_name": COMFYUI_CKPT
            },
            "class_type": "CheckpointLoaderSimple"
        },
        "5": {
            "inputs": {
                "width": 540,   # 540x960 gera muito rápido em SD 1.5 e evita distorções
                "height": 960,
                "batch_size": 1
            },
            "class_type": "EmptyLatentImage"
        },
        "6": {
            "inputs": {
                "text": prompt_text,
                "clip": ["4", 1]
            },
            "class_type": "CLIPTextEncode"
        },
        "7": {
            "inputs": {
                "text": negative_text,
                "clip": ["4", 1]
            },
            "class_type": "CLIPTextEncode"
        },
        "8": {
            "inputs": {
                "samples": ["3", 0],
                "vae": ["4", 2]
            },
            "class_type": "VAEDecode"
        },
        "9": {
            "inputs": {
                "filename_prefix": "autofactory_cli",
                "images": ["8", 0]
            },
            "class_type": "SaveImage"
        }
    }

    try:
        # Enviar o workflow para a fila
        prompt_res = requests.post(f"{COMFYUI_URL}/prompt", json={"prompt": prompt_workflow}, timeout=10)
        prompt_res.raise_for_status()
        prompt_id = prompt_res.json()["prompt_id"]
        logger.info(f"Fila do ComfyUI aceitou a tarefa. Prompt ID: {prompt_id}. Aguardando conclusão...")

        # Poll no history até finalizar
        while True:
            history_res = requests.get(f"{COMFYUI_URL}/history/{prompt_id}", timeout=10)
            history_res.raise_for_status()
            history_data = history_res.json()
            
            if prompt_id in history_data:
                logger.info("Imagem gerada no ComfyUI!")
                outputs = history_data[prompt_id]["outputs"]
                image_info = outputs["9"]["images"][0]
                filename = image_info["filename"]
                subfolder = image_info.get("subfolder", "")
                image_type = image_info.get("type", "output")
                
                # Baixar o arquivo de imagem gerado
                view_url = f"{COMFYUI_URL}/view?filename={filename}&subfolder={subfolder}&type={image_type}"
                img_res = requests.get(view_url, timeout=20)
                img_res.raise_for_status()
                
                with open(output_file, "wb") as f:
                    f.write(img_res.content)
                logger.info(f"Imagem baixada e salva com sucesso em: {output_file}")
                return True
            
            time.sleep(2)
    except Exception as e:
        logger.error(f"Erro ao gerar imagem no ComfyUI: {e}")
        return False

def build_video_moviepy(audio_path, image_paths, srt_path, output_video_path):
    """
    Monta o vídeo final mesclando áudio, imagens sincronizadas por cenas e legendas usando MoviePy.
    """
    logger.info("Carregando dependências do MoviePy...")
    from moviepy import AudioFileClip, ImageClip, CompositeVideoClip
    
    logger.info("Iniciando montagem do vídeo...")
    audio = AudioFileClip(audio_path)
    total_duration = audio.duration
    
    # Se tivermos ex: 2 imagens, dividimos a duração total igualmente entre elas
    num_scenes = len(image_paths)
    scene_duration = total_duration / num_scenes
    
    clips = []
    for idx, img_path in enumerate(image_paths):
        start_time = idx * scene_duration
        # O último clip garante que cobre até o fim certinho
        end_time = total_duration if idx == num_scenes - 1 else (idx + 1) * scene_duration
        
        # Redimensiona e estica imagem para 1080x1920
        img_clip = ImageClip(str(img_path))
        img_clip = img_clip.resized((1080, 1920))
        img_clip = img_clip.with_start(start_time).with_end(end_time)
        clips.append(img_clip)

    # Legendas com Pillow direto para evitar erro do ImageMagick
    if os.path.exists(srt_path):
        try:
            logger.info("Parseando legendas SRT...")
            from PIL import Image, ImageDraw, ImageFont
            from moviepy import ImageClip
            
            # Helper para parsear SRT simples
            def parse_srt(path):
                with open(path, "r", encoding="utf-8") as f:
                    content = f.read()
                blocks = content.strip().split("\n\n")
                subs = []
                for b in blocks:
                    lines = b.split("\n")
                    if len(lines) >= 3:
                        time_line = lines[1]
                        times = time_line.split(" --> ")
                        def to_sec(t):
                            h, m, s_ms = t.split(":")
                            s, ms = s_ms.split(",")
                            return int(h)*3600 + int(m)*60 + int(s) + int(ms)/1000.0
                        
                        start = to_sec(times[0])
                        end = to_sec(times[1])
                        text = " ".join(lines[2:])
                        subs.append((start, end, text))
                return subs

            subs = parse_srt(srt_path)
            font_size = 46
            
            # Carregar a fonte Charm-Bold ou Arial caso falhe
            try:
                font = ImageFont.truetype(FONT_PATH, font_size)
            except Exception:
                logger.warning("Fonte personalizada não encontrada. Usando fonte padrão do sistema...")
                font = ImageFont.load_default()

            for start, end, text in subs:
                # Criar imagem transparente para a legenda
                img_txt = Image.new("RGBA", (1080, 1920), (0, 0, 0, 0))
                draw = ImageDraw.Draw(img_txt)
                
                # Quebrar texto longo em linhas
                words = text.split()
                lines = []
                current_line = []
                for w in words:
                    current_line.append(w)
                    test_str = " ".join(current_line)
                    # Verifica largura do texto na imagem
                    bbox = draw.textbbox((0, 0), test_str, font=font)
                    w_text = bbox[2] - bbox[0]
                    if w_text > 800: # largura máxima de 800px para manter margens
                        current_line.pop()
                        lines.append(" ".join(current_line))
                        current_line = [w]
                if current_line:
                    lines.append(" ".join(current_line))
                
                wrapped_text = "\n".join(lines)
                
                # Desenhar texto com outline preto e letras amarelas (estilo viral)
                # Posição centralizada horizontalmente e nos 75% da altura vertical
                y_text = 1400
                for line in lines:
                    bbox = draw.textbbox((0, 0), line, font=font)
                    text_w = bbox[2] - bbox[0]
                    text_h = bbox[3] - bbox[1]
                    x_text = (1080 - text_w) // 2
                    
                    # Desenhar contorno (stroke)
                    stroke_w = 4
                    for ox in range(-stroke_w, stroke_w + 1):
                        for oy in range(-stroke_w, stroke_w + 1):
                            draw.text((x_text + ox, y_text + oy), line, font=font, fill=(0, 0, 0, 255))
                            
                    # Desenhar texto
                    draw.text((x_text, y_text), line, font=font, fill=(255, 255, 0, 255))
                    y_text += text_h + 15
                
                # Transformar em Clip
                import numpy as np
                img_array = np.array(img_txt)
                sub_clip = ImageClip(img_array).with_start(start).with_end(end)
                clips.append(sub_clip)
                
            logger.info("Legendas integradas com sucesso!")
        except Exception as e:
            logger.error(f"Erro ao renderizar legendas personalizadas via Pillow: {e}")

    # Criar composição
    video = CompositeVideoClip(clips, size=(1080, 1920))
    video = video.with_audio(audio)
    video = video.with_duration(total_duration)
    
    # Renderizar vídeo final
    logger.info(f"Renderizando arquivo final em {output_video_path}...")
    video.write_videofile(
        output_video_path,
        fps=30,
        codec="libx264",
        audio_codec="aac",
        preset="fast",
        threads=4
    )
    logger.info("✅ Vídeo gerado com sucesso!")
    
    # Limpar clips
    audio.close()
    video.close()

def run_pipeline(theme):
    """
    Função principal do pipeline.
    """
    output_dir = ROOT_DIR / "output_test"
    output_dir.mkdir(exist_ok=True)
    
    audio_path = str(output_dir / "narration.mp3")
    srt_path = str(output_dir / "subtitles.srt")
    video_path = str(output_dir / "final_output.mp4")
    
    # 1. Gerar Roteiro
    script_data = get_script_llm(theme)
    if not script_data:
        logger.error("Abortando pipeline: falha na roteirização.")
        return False
        
    # 2. Gerar Áudio
    narration_text = script_data["narracao_completa"]
    if not generate_voice(narration_text, audio_path):
        logger.error("Abortando pipeline: falha no áudio.")
        return False
        
    # 3. Gerar Legendas
    if not generate_subtitles(audio_path, srt_path):
        logger.error("Abortando pipeline: falha na transcrição.")
        return False
        
    # 4. Gerar Imagens de Apoio
    image_paths = []
    for cena in script_data["cenas"]:
        img_file = output_dir / f"scene_{cena['id']}.png"
        prompt = cena["prompt_imagem"]
        negative = cena["negativo_imagem"]
        
        if generate_comfyui_image(prompt, negative, str(img_file)):
            image_paths.append(img_file)
        else:
            logger.error(f"Abortando pipeline: falha ao gerar imagem para a cena {cena['id']}.")
            return False
            
    # 5. Montar Vídeo Final
    try:
        build_video_moviepy(audio_path, image_paths, srt_path, video_path)
        logger.info(f"✨ PROCESSO CONCLUÍDO! Seu vídeo de teste está pronto em: {video_path}")
        return True
    except Exception as e:
        logger.error(f"Erro na montagem do vídeo final: {e}")
        return False

if __name__ == "__main__":
    if len(sys.argv) > 1:
        theme = " ".join(sys.argv[1:])
    else:
        theme = "Curiosidades sobre o Planeta Marte"
        
    run_pipeline(theme)
