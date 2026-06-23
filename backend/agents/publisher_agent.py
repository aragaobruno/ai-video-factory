import os
import json
import socket
from pathlib import Path
from typing import Optional
from loguru import logger

# Google API Client imports
import google.oauth2.credentials
import google_auth_oauthlib.flow
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from googleapiclient.http import MediaFileUpload

# Scopes exigidos para upload no YouTube
SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]

SECRETS_FILE = Path(__file__).resolve().parent.parent / "client_secrets.json"
def get_token_file(profile_id: Optional[int] = None) -> Path:
    if profile_id:
        return Path(__file__).resolve().parent.parent / f"token_profile_{profile_id}.json"
    return Path(__file__).resolve().parent.parent / "token.json"

def get_authenticated_service(profile_id: Optional[int] = None):
    """Realiza a autenticação OAuth2 e retorna o cliente da API do YouTube."""
    credentials = None
    token_file = get_token_file(profile_id)
    
    # Se já existir o token de acesso salvo, carrega
    if token_file.exists():
        try:
            from google.auth.transport.requests import Request
            import pickle
            with open(token_file, "rb") as token:
                credentials = pickle.load(token)
            
            # Se o token estiver expirado, atualiza
            if credentials and credentials.expired and credentials.refresh_token:
                logger.info(f"Token do YouTube (Profile {profile_id}) expirado. Atualizando...")
                credentials.refresh(Request())
                with open(token_file, "wb") as token:
                    pickle.dump(credentials, token)
        except Exception as e:
            logger.error(f"Erro ao carregar {token_file.name}: {e}")
            credentials = None

    # Se não houver credenciais válidas, inicia o fluxo de login no navegador
    if not credentials or not credentials.valid:
        if not SECRETS_FILE.exists():
            logger.warning("Arquivo 'client_secrets.json' do YouTube API não encontrado na pasta backend.")
            return None
            
        logger.info(f"Iniciando fluxo de login OAuth2 para o YouTube (Profile {profile_id})...")
        flow = google_auth_oauthlib.flow.InstalledAppFlow.from_client_secrets_file(
            str(SECRETS_FILE), SCOPES
        )
        
        # Abre o navegador local do usuário para autorizar a conta do canal
        credentials = flow.run_local_server(port=0, authorization_prompt_message="")
        
        # Salva o token para as próximas execuções
        import pickle
        with open(token_file, "wb") as token:
            pickle.dump(credentials, token)
        logger.info(f"Token do YouTube para Profile {profile_id} salvo com sucesso!")

    return build("youtube", "v3", credentials=credentials)

def upload_shorts(video_path: str, title: str, description: str, privacy_status: str = "public", profile_id: Optional[int] = None) -> dict:
    """
    Faz o upload de um vídeo vertical para o YouTube e o classifica como Shorts.
    
    Args:
        video_path (str): Caminho local do arquivo .mp4
        title (str): Título do vídeo
        description (str): Descrição do vídeo
        privacy_status (str): "public", "private" ou "unlisted"
        profile_id (int, optional): ID do perfil para isolamento do token do canal
        
    Returns:
        dict: Resultado com id do vídeo e status do upload
    """
    if not os.path.exists(video_path):
        logger.error(f"Arquivo de vídeo não encontrado para upload: {video_path}")
        return {"success": False, "error": "Vídeo não encontrado"}

    # Garantir que o título contenha #Shorts e limitar a 100 caracteres
    clean_title = title if "#Shorts" in title else f"{title} #Shorts"
    clean_title = clean_title[:100]

    # Injetar #Shorts na descrição também
    clean_desc = description if "#Shorts" in description else f"{description}\n\n#Shorts #viral"

    youtube = get_authenticated_service(profile_id)
    if not youtube:
        logger.warning("YouTube API não configurada. Salvando apenas localmente.")
        return {"success": False, "error": "Credenciais ausentes (insira client_secrets.json na pasta backend)"}

    body = {
        "snippet": {
            "title": clean_title,
            "description": clean_desc,
            "tags": ["shorts", "viral", "autofactory", "ia"],
            "categoryId": "22"  # Pessoas e Blogs
        },
        "status": {
            "privacyStatus": privacy_status,
            "selfDeclaredMadeForKids": False
        }
    }

    logger.info(f"Iniciando upload para o YouTube: {clean_title}...")
    try:
        # Configurar upload em chunks
        media = MediaFileUpload(
            video_path, 
            mimetype="video/mp4", 
            chunksize=1024 * 1024, 
            resumable=True
        )
        
        request = youtube.videos().insert(
            part="snippet,status",
            body=body,
            media_body=media
        )
        
        response = None
        while response is None:
            status, response = request.next_chunk()
            if status:
                logger.info(f"Progresso do upload: {int(status.progress() * 100)}%")
                
        video_id = response.get("id")
        logger.info(f"✅ Vídeo publicado com sucesso no YouTube! Video ID: {video_id}")
        return {
            "success": True,
            "video_id": video_id,
            "url": f"https://youtube.com/shorts/{video_id}"
        }

    except HttpError as e:
        logger.error(f"Erro na API do YouTube: {e}")
        return {"success": False, "error": str(e)}
    except Exception as e:
        logger.error(f"Erro inesperado no upload do YouTube: {e}")
        return {"success": False, "error": str(e)}
