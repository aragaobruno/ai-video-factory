import sqlite3
from pathlib import Path
from loguru import logger

DB_PATH = Path(__file__).resolve().parent / "autofactory.db"

def get_db_connection():
    """Retorna uma conexão com o banco SQLite."""
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    """Cria as tabelas necessárias se elas não existirem."""
    logger.info(f"Inicializando banco de dados em: {DB_PATH}")
    conn = get_db_connection()
    cursor = conn.cursor()

    # Tabela de Perfis de Nicho
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS profiles (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        system_prompt TEXT,
        voice_name TEXT DEFAULT 'pf_dora',
        font_family TEXT DEFAULT 'Charm-Bold.ttf',
        font_color TEXT DEFAULT '#FFFF00',
        font_size INTEGER DEFAULT 46,
        music_style TEXT,
        schedule_interval INTEGER DEFAULT 24, -- em horas
        publish_tiktok INTEGER DEFAULT 0, -- 0=false, 1=true
        publish_instagram INTEGER DEFAULT 0,
        publish_youtube INTEGER DEFAULT 0,
        is_active INTEGER DEFAULT 1,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """)

    # Executar migrações para novas colunas do UGC no profiles
    try:
        cursor.execute("ALTER TABLE profiles ADD COLUMN video_style TEXT DEFAULT 'slideshow'")
        logger.info("Coluna 'video_style' adicionada à tabela profiles.")
    except sqlite3.OperationalError:
        pass  # Já existe
    try:
        cursor.execute("ALTER TABLE profiles ADD COLUMN influencer_avatar_id INTEGER")
        logger.info("Coluna 'influencer_avatar_id' adicionada à tabela profiles.")
    except sqlite3.OperationalError:
        pass  # Já existe
    try:
        cursor.execute("ALTER TABLE profiles ADD COLUMN product_image_path TEXT")
        logger.info("Coluna 'product_image_path' adicionada à tabela profiles.")
    except sqlite3.OperationalError:
        pass  # Já existe

    # Tabela de Templates de Apresentadoras (Influencers)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS influencer_templates (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        master_image_path TEXT NOT NULL,
        prompt_description TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """)

    # Tabela de Tarefas/Vídeos
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS tasks (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        profile_id INTEGER NOT NULL,
        status TEXT DEFAULT 'pending', -- pending, writing, generating_assets, compiling, completed, failed
        theme TEXT NOT NULL,
        video_path TEXT,
        script_text TEXT,
        publish_status TEXT, -- JSON com status por rede (ex: {"youtube": "success"})
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY(profile_id) REFERENCES profiles(id) ON DELETE CASCADE
    )
    """)

    # Tabela de Logs dos Agentes (Stream em Tempo Real)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS agent_logs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        task_id INTEGER NOT NULL,
        agent_name TEXT NOT NULL, -- Roteirista, Voz, Legenda, Arte, Editor, Publicador, Influenciador
        message TEXT NOT NULL,
        level TEXT DEFAULT 'INFO',
        timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY(task_id) REFERENCES tasks(id) ON DELETE CASCADE
    )
    """)

    # Inserir alguns perfis/nichos de exemplo se a tabela estiver vazia
    cursor.execute("SELECT COUNT(*) FROM profiles")
    if cursor.fetchone()[0] == 0:
        logger.info("Criando perfis de nicho iniciais de exemplo...")
        
        # Exemplo 1: Estoicismo
        cursor.execute("""
        INSERT INTO profiles (name, system_prompt, voice_name, font_color, font_size, schedule_interval, publish_youtube)
        VALUES (
            'Mente Estóica',
            'Você é um filósofo estoico clássico. Crie roteiros curtos com reflexões profundas sobre resiliência, sabedoria mental e autocontrole. Use um tom calmo, austero e inspirador.',
            'pm_alex', -- voz masculina nativa PT-BR
            '#FFFFFF', -- legenda branca
            44,
            12, -- postar a cada 12 horas
            1
        )
        """)

        # Exemplo 2: Curiosidades
        cursor.execute("""
        INSERT INTO profiles (name, system_prompt, voice_name, font_color, font_size, schedule_interval, publish_youtube)
        VALUES (
            'Curiosidades do Universo',
            'Você é um narrador dinâmico e entusiasmado de fatos científicos do canal de curiosidades. Crie roteiros rápidos, com curiosidades bizarras e fatos chocantes sobre o espaço, ciência e história humana.',
            'pf_dora', -- voz feminina nativa PT-BR
            '#FFFF00', -- legenda amarela
            48,
            24, -- postar a cada 24 horas
            1
        )
        """)

    # Inserir alguns templates de apresentadoras se a tabela estiver vazia
    cursor.execute("SELECT COUNT(*) FROM influencer_templates")
    if cursor.fetchone()[0] == 0:
        logger.info("Criando templates de apresentadoras iniciais de exemplo...")
        # Certificar que a pasta templates existe dentro de output_test
        templates_dir = DB_PATH.parent.parent / "output_test" / "templates"
        templates_dir.mkdir(parents=True, exist_ok=True)
        
        cursor.execute("""
        INSERT INTO influencer_templates (name, master_image_path, prompt_description)
        VALUES (
            'Amanda (UGC Fitness)',
            '/videos/templates/amanda.png',
            '25yo Brazilian woman with athletic build, messy curly brown hair, wearing a grey basic t-shirt, casual messy bedroom background, direct front-camera flash, shot on smartphone'
        )
        """)
        cursor.execute("""
        INSERT INTO influencer_templates (name, master_image_path, prompt_description)
        VALUES (
            'Juliana (Moda/Cosméticos)',
            '/videos/templates/juliana.png',
            '28yo Brazilian woman with straight blonde hair in a messy bun, casual home clothes, minimal makeup, cozy apartment living room background, natural soft window side-light, smartphone photo'
        )
        """)

    conn.commit()
    conn.close()
    logger.info("Banco de dados inicializado com sucesso!")

if __name__ == "__main__":
    init_db()
