import os
import sys
import time
import random
import requests
from pathlib import Path
from loguru import logger

COMFYUI_URL = "http://localhost:8188"
COMFYUI_CKPT = "realisticVisionV60B1_v51HyperVAE.safetensors"

def check_comfyui_node_availability(node_class_name: str) -> bool:
    """
    Verifica se um nó específico está disponível no ComfyUI local.
    """
    try:
        res = requests.get(f"{COMFYUI_URL}/object_info", timeout=5)
        res.raise_for_status()
        available_nodes = res.json()
        return node_class_name in available_nodes
    except Exception as e:
        logger.warning(f"Não foi possível consultar os nós do ComfyUI: {e}")
        return False

def generate_portrait(prompt_text: str, negative_text: str, output_file: str) -> bool:
    """
    Gera uma imagem de retrato da influenciadora via API do ComfyUI (realisticVision).
    """
    logger.info(f"Influenciador: Iniciando geração de retrato com prompt: '{prompt_text[:60]}...'")
    seed = random.randint(1000000, 9999999)
    
    # Workflow clássico de Text-To-Image 540x960 (rápido em SD 1.5)
    workflow = {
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
                "width": 540,
                "height": 960,
                "batch_size": 1
            },
            "class_type": "EmptyLatentImage"
        },
        "6": {
            "inputs": {
                "text": f"candid amateur phone selfie of a {prompt_text}, raw photo, natural skin texture with visible pores and slight blemishes, messy hair, casual lighting, shot on smartphone",
                "clip": ["4", 1]
            },
            "class_type": "CLIPTextEncode"
        },
        "7": {
            "inputs": {
                "text": f"blurry, low quality, distorted, cartoon, graphic, illustration, sketch, text, logo, watermark, studio lighting, professional photography, perfect skin, airbrushed, plastic skin, makeup, beauty filter, staged commercial, DSLR, 3d render, cg, {negative_text}",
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
                "filename_prefix": "autofactory_portrait",
                "images": ["8", 0]
            },
            "class_type": "SaveImage"
        }
    }
    
    try:
        res = requests.post(f"{COMFYUI_URL}/prompt", json={"prompt": workflow}, timeout=10)
        res.raise_for_status()
        prompt_id = res.json()["prompt_id"]
        
        while True:
            history_res = requests.get(f"{COMFYUI_URL}/history/{prompt_id}", timeout=5)
            history_res.raise_for_status()
            history_data = history_res.json()
            
            if prompt_id in history_data:
                outputs = history_data[prompt_id]["outputs"]
                image_info = outputs["9"]["images"][0]
                filename = image_info["filename"]
                subfolder = image_info.get("subfolder", "")
                image_type = image_info.get("type", "output")
                
                view_url = f"{COMFYUI_URL}/view?filename={filename}&subfolder={subfolder}&type={image_type}"
                img_res = requests.get(view_url, timeout=20)
                img_res.raise_for_status()
                
                # Garantir pasta de destino
                os.makedirs(os.path.dirname(output_file), exist_ok=True)
                with open(output_file, "wb") as f:
                    f.write(img_res.content)
                logger.info(f"Retrato da apresentadora salvo com sucesso em: {output_file}")
                return True
            
            time.sleep(1.5)
            
    except Exception as e:
        logger.error(f"Erro ao chamar API do ComfyUI para retrato: {e}")
        return False

def generate_video_ugc(
    portrait_path: str, 
    product_path: str, 
    audio_path: str, 
    srt_path: str, 
    output_video_path: str,
    visual_prompt: str = ""
) -> bool:
    """
    Orquestra a geração do vídeo UGC mesclando apresentadora, produto, fala e sincronização.
    """
    logger.info("Influenciador: Iniciando geração de vídeo UGC...")
    
    # Obter a duração do áudio no início para limitar a quantidade de frames do driver carregados
    audio_duration = 10.0
    try:
        from moviepy import AudioFileClip
        audio_clip = AudioFileClip(audio_path)
        audio_duration = audio_clip.duration
        audio_clip.close()
        logger.info(f"Influenciador: Duração do áudio detectada: {audio_duration:.2f} segundos.")
    except Exception as e_aud:
        logger.warning(f"Influenciador: Não foi possível obter duração do áudio: {e_aud}. Usando fallback de 10s.")

    # 30 fps * duration + margem de segurança de 15 frames (0.5s)
    frame_load_cap = int(audio_duration * 30) + 15
    logger.info(f"Influenciador: Limite de frames definido para {frame_load_cap} (fps=30).")

    # Verificar se as dependências do ComfyUI_EchoMimic estão ativas
    has_echo_mimic = check_comfyui_node_availability("Echo_LoadModel")
    
    if has_echo_mimic:
        logger.info("Nó 'EchoMimic' detectado no ComfyUI! Executando renderização do avatar falante...")
        try:
            # 1. Upload do retrato
            logger.info(f"Influenciador: Fazendo upload do retrato {portrait_path} para o ComfyUI...")
            with open(portrait_path, "rb") as f:
                port_data = f.read()
            res_port = requests.post(
                f"{COMFYUI_URL}/upload/image",
                files={"image": (os.path.basename(portrait_path), port_data)},
                data={"overwrite": "true"},
                timeout=30
            )
            res_port.raise_for_status()
            portrait_name = res_port.json()["name"]
            
            # 2. Upload do áudio
            logger.info(f"Influenciador: Fazendo upload do áudio {audio_path} para o ComfyUI...")
            with open(audio_path, "rb") as f:
                audio_data = f.read()
            res_audio = requests.post(
                f"{COMFYUI_URL}/upload/image",
                files={"image": (os.path.basename(audio_path), audio_data)},
                data={"overwrite": "true"},
                timeout=30
            )
            res_audio.raise_for_status()
            audio_name = res_audio.json()["name"]
            
            # 3. Submeter workflow do EchoMimic (V1 audio_drived com LowVRAM e block offloading)
            workflow = {
                "1": {
                    "inputs": {
                        "image": portrait_name
                    },
                    "class_type": "LoadImage"
                },
                "2": {
                    "inputs": {
                        "audio": audio_name
                    },
                    "class_type": "LoadAudio"
                },
                "3": {
                    "inputs": {
                        "vae": "sd-vae-ft-mse.safetensors",
                        "lora": "None",
                        "denoising": True,
                        "infer_mode": "audio_drived",
                        "lowvram": True,
                        "teacache_offload": True,
                        "block_offload": True,
                        "use_mmgp": "None",
                        "version": "V1"
                    },
                    "class_type": "Echo_LoadModel"
                },
                "4": {
                    "inputs": {
                        "info": ["3", 1],
                        "image": ["1", 0],
                        "audio": ["2", 0],
                        "prompt": "Gesture, Body, Face Expressions and Movements: The eyes are looking directly at the camera. Neutral expression.",
                        "negative_prompt": "distortion, low quality",
                        "pose_dir": "pose_01",
                        "width": 512,
                        "height": 512,
                        "fps": 24.0,
                        "facemask_ratio": 0.1,
                        "facecrop_ratio": 0.8,
                        "length": int(audio_duration * 24),
                        "partial_video_length": 65,
                        "draw_mouse": False,
                        "motion_sync_": False
                    },
                    "class_type": "Echo_Predata"
                },
                "5": {
                    "inputs": {
                        "model": ["3", 0],
                        "emb": ["4", 0],
                        "seed": random.randint(1000, 99999),
                        "cfg": 3.5,
                        "steps": 20,
                        "sample_rate": 16000,
                        "context_frames": 12,
                        "context_overlap": 3,
                        "save_video": False
                    },
                    "class_type": "Echo_Sampler"
                },
                "6": {
                    "inputs": {
                        "images": ["5", 0],
                        "audio": ["2", 0],
                        "frame_rate": ["5", 1],
                        "loop_count": 0,
                        "filename_prefix": "UGC_EchoMimic",
                        "format": "video/h264-mp4",
                        "pix_fmt": "yuv420p",
                        "crf": 19,
                        "save_metadata": True,
                        "pingpong": False,
                        "save_output": True
                    },
                    "class_type": "VHS_VideoCombine"
                }
            }
            
            logger.info("Influenciador: Enviando prompt de animação EchoMimic para a API do ComfyUI...")
            res_prompt = requests.post(f"{COMFYUI_URL}/prompt", json={"prompt": workflow}, timeout=10)
            res_prompt.raise_for_status()
            prompt_id = res_prompt.json()["prompt_id"]
            
            # 4. Polling da história
            logger.info(f"Influenciador: Aguardando renderização EchoMimic (Prompt ID: {prompt_id})...")
            comfy_video_path = None
            while True:
                hist_res = requests.get(f"{COMFYUI_URL}/history/{prompt_id}", timeout=5)
                hist_res.raise_for_status()
                hist_data = hist_res.json()
                
                if prompt_id in hist_data:
                    outputs = hist_data[prompt_id]["outputs"]
                    node_out = outputs.get("6", {})  # VHS_VideoCombine é o nó 6
                    if "gifs" in node_out:
                        file_info = node_out["gifs"][0]
                        out_filename = file_info["filename"]
                        out_subfolder = file_info.get("subfolder", "")
                        out_type = file_info.get("type", "output")
                        
                        view_url = f"{COMFYUI_URL}/view?filename={out_filename}&subfolder={out_subfolder}&type={out_type}"
                        logger.info(f"Influenciador: Baixando vídeo do ComfyUI: {view_url}")
                        vid_res = requests.get(view_url, timeout=60)
                        vid_res.raise_for_status()
                        
                        temp_dir = Path(output_video_path).parent / "temp"
                        temp_dir.mkdir(exist_ok=True, parents=True)
                        comfy_video_path = str(temp_dir / f"echomimic_temp_{prompt_id}.mp4")
                        with open(comfy_video_path, "wb") as f:
                            f.write(vid_res.content)
                        logger.info(f"Influenciador: Vídeo animado EchoMimic baixado com sucesso em: {comfy_video_path}")
                    break
                time.sleep(2)
                
            if comfy_video_path and os.path.exists(comfy_video_path):
                portrait_path = comfy_video_path
                logger.info(f"Influenciador: Usando vídeo animado do apresentador para compilação: {portrait_path}")
            else:
                logger.warning("Influenciador: Vídeo animado não obtido. Usando fallback estático.")
                
        except Exception as e:
            logger.error(f"Influenciador: Falha na animação EchoMimic: {e}. Iniciando fallback estático...")
            
    # Compilação Dinâmica via MoviePy
    logger.info("Iniciando renderização dinâmica local via MoviePy/FFmpeg...")
    
    try:
        from moviepy import AudioFileClip, ImageClip, CompositeVideoClip, VideoClip
        
        audio = AudioFileClip(audio_path)
        total_duration = audio.duration
        
        clips = []
        
        # Helper para fotos (com Ken Burns zoom) ou vídeo
        def create_video_or_zoom_clip(file_path, start, end, target_size=(1080, 1920)):
            ext = os.path.splitext(str(file_path))[1].lower()
            target_dur = end - start
            if ext in [".mp4", ".avi", ".mov", ".mkv"]:
                from moviepy import VideoFileClip
                clip = VideoFileClip(str(file_path))
                if clip.duration < target_dur:
                    from moviepy.video.fx import Loop
                    clip = clip.with_effects([Loop(duration=target_dur)])
                else:
                    clip = clip.subclipped(0, target_dur)
                clip = clip.resized(target_size)
                clip = clip.with_start(start).with_end(end)
                return clip
            else:
                clip = ImageClip(str(file_path))
                clip = clip.resized(target_size)
                clip = clip.with_start(start).with_end(end)
                
                duration = end - start
                def make_zoom(t):
                    scale = 1.0 + 0.08 * (t / duration)
                    w, h = clip.size
                    from PIL import Image
                    pil_img = Image.fromarray(clip.get_frame(t))
                    new_w = int(w * scale)
                    new_h = int(h * scale)
                    pil_img = pil_img.resize((new_w, new_h), Image.Resampling.LANCZOS)
                    left = (new_w - w) // 2
                    top = (new_h - h) // 2
                    cropped = pil_img.crop((left, top, left + w, top + h))
                    import numpy as np
                    return np.array(cropped)
                return VideoClip(make_zoom, duration=duration).with_start(start).with_end(end)
                
        c1_end = min(4.0, total_duration / 2.0)
        c3_start = max(total_duration - 3.0, c1_end)
        
        # Adicionar apresentadora no início
        clips.append(create_video_or_zoom_clip(portrait_path, 0, c1_end))
        
        # Adicionar produto no meio
        if product_path and os.path.exists(product_path):
            clips.append(create_video_or_zoom_clip(product_path, c1_end, c3_start))
        else:
            clips.append(create_video_or_zoom_clip(portrait_path, c1_end, c3_start))
            
        # Adicionar apresentadora no final (fechamento)
        clips.append(create_video_or_zoom_clip(portrait_path, c3_start, total_duration))
        
        # Adicionar legenda SRT dinâmica se existir
        if os.path.exists(srt_path):
            try:
                from PIL import Image, ImageDraw, ImageFont
                
                # Parse simples de legenda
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

                # Tentar ler a fonte padrão da pasta do MoneyPrinterTurbo de forma relativa
                default_font = Path(__file__).resolve().parent.parent.parent.parent / "MoneyPrinterTurbo" / "resource" / "fonts" / "Charm-Bold.ttf"
                FONT_PATH = os.getenv("FONT_PATH", str(default_font))
                font_size = 46
                try:
                    font = ImageFont.truetype(FONT_PATH, font_size)
                except Exception:
                    font = ImageFont.load_default()

                for start, end, text in subs:
                    img_txt = Image.new("RGBA", (1080, 1920), (0, 0, 0, 0))
                    draw = ImageDraw.Draw(img_txt)
                    
                    # Quebrar linhas
                    words = text.split()
                    lines = []
                    current_line = []
                    for w in words:
                        current_line.append(w)
                        bbox = draw.textbbox((0, 0), " ".join(current_line), font=font)
                        if (bbox[2] - bbox[0]) > 800:
                            current_line.pop()
                            lines.append(" ".join(current_line))
                            current_line = [w]
                    if current_line:
                        lines.append(" ".join(current_line))
                        
                    y_text = 1450
                    for line in lines:
                        bbox = draw.textbbox((0, 0), line, font=font)
                        text_w = bbox[2] - bbox[0]
                        text_h = bbox[3] - bbox[1]
                        x_text = (1080 - text_w) // 2
                        
                        # Stroke
                        stroke_w = 4
                        for ox in range(-stroke_w, stroke_w + 1):
                            for oy in range(-stroke_w, stroke_w + 1):
                                draw.text((x_text + ox, y_text + oy), line, font=font, fill=(0, 0, 0, 255))
                        # Text (letras amarelas vibrantes de alta retenção)
                        draw.text((x_text, y_text), line, font=font, fill=(255, 255, 0, 255))
                        y_text += text_h + 15
                        
                    import numpy as np
                    img_array = np.array(img_txt)
                    sub_clip = ImageClip(img_array).with_start(start).with_end(end)
                    clips.append(sub_clip)
                    
            except Exception as e_srt:
                logger.error(f"Erro ao renderizar legendas no fallback UGC: {e_srt}")
                
        # Adicionar aviso discreto de EchoMimic se ele estiver desligado
        if not has_echo_mimic:
            try:
                from PIL import Image, ImageDraw, ImageFont
                img_notice = Image.new("RGBA", (1080, 1920), (0, 0, 0, 0))
                draw = ImageDraw.Draw(img_notice)
                notice_text = "[Modo Fallback: Para animar o rosto, instale o nó EchoMimic]"
                # Desenhar no topo
                draw.text((50, 100), notice_text, fill=(255, 255, 255, 120))
                import numpy as np
                clips.append(ImageClip(np.array(img_notice)).with_start(0).with_end(total_duration))
            except Exception:
                pass
                
        # Compilar vídeo final
        video = CompositeVideoClip(clips, size=(1080, 1920))
        video = video.with_audio(audio)
        
        # Gravar arquivo
        os.makedirs(os.path.dirname(output_video_path), exist_ok=True)
        video.write_videofile(
            output_video_path,
            fps=24,
            codec="libx264",
            audio_codec="aac",
            temp_audiofile=str(Path(output_video_path).parent / "temp_audio.m4a"),
            remove_temp=True,
            logger=None
        )
        
        # Limpeza
        audio.close()
        video.close()
        logger.info(f"Vídeo UGC finalizado com sucesso em: {output_video_path}")
        return True
        
    except Exception as e:
        logger.error(f"Erro crítico na compilação do vídeo UGC: {e}")
        return False
