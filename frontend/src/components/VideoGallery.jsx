import React, { useState, useEffect } from 'react';
import { Play, Calendar, ExternalLink, RefreshCw, CheckCircle, ShieldAlert } from 'lucide-react';

export default function VideoGallery() {
  const [tasks, setTasks] = useState([]);
  const [playingVideo, setPlayingVideo] = useState(null);

  const fetchVideos = async () => {
    try {
      const res = await fetch('http://localhost:8000/api/tasks');
      const data = await res.json();
      // Filtrar apenas tarefas completadas (que possuem um vídeo final)
      const completed = data.filter(t => t.status === 'completed' && t.video_path);
      setTasks(completed);
    } catch (err) {
      console.error("Erro ao buscar biblioteca:", err);
    }
  };

  useEffect(() => {
    fetchVideos();
    const interval = setInterval(fetchVideos, 5000);
    return () => clearInterval(interval);
  }, []);

  return (
    <div style={{ display: 'grid', gridTemplateColumns: '1fr', gap: '24px' }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
        <div>
          <h2 style={{ fontSize: '1.5rem', fontWeight: 600 }}>Biblioteca de Conteúdo</h2>
          <p style={{ color: 'var(--text-secondary)', fontSize: '0.9rem' }}>Todos os seus vídeos curtos prontos gerados de forma autônoma pelos agentes.</p>
        </div>
        <button 
          onClick={fetchVideos}
          style={{ 
            display: 'flex', alignItems: 'center', gap: '6px', background: 'transparent', 
            border: '1px solid var(--glass-border)', color: '#fff', padding: '8px 12px', 
            borderRadius: '6px', cursor: 'pointer', fontSize: '0.85rem' 
          }}
        >
          <RefreshCw size={14} /> Atualizar
        </button>
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(280px, 1fr))', gap: '20px' }}>
        {tasks.map(t => {
          // Parse status de publicação
          let pubStatus = {};
          if (t.publish_status) {
            try {
              pubStatus = JSON.parse(t.publish_status);
            } catch (e) {}
          }

          const videoUrl = `http://localhost:8000${t.video_path}`;

          return (
            <div key={t.id} className="glass glass-interactive" style={{ borderRadius: '12px', overflow: 'hidden', display: 'flex', flexDirection: 'column' }}>
              {/* Thumbnail Simulado com Botão Play */}
              <div 
                onClick={() => setPlayingVideo(videoUrl)}
                style={{ 
                  height: '240px', 
                  backgroundColor: '#161622', 
                  position: 'relative', 
                  cursor: 'pointer',
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'center',
                  background: 'linear-gradient(45deg, #121216, #1e1b29)'
                }}
              >
                <div style={{
                  position: 'absolute',
                  inset: 0,
                  display: 'flex',
                  flexDirection: 'column',
                  justifyContent: 'space-between',
                  padding: '12px',
                  background: 'linear-gradient(to bottom, rgba(0,0,0,0.4), transparent, rgba(0,0,0,0.6))'
                }}>
                  <span style={{ alignSelf: 'flex-start', background: 'hsla(var(--primary), 0.75)', color: '#fff', fontSize: '0.7rem', padding: '4px 8px', borderRadius: '4px', fontWeight: 600 }}>
                    {t.profile_name}
                  </span>
                  
                  <span style={{ display: 'flex', alignItems: 'center', gap: '4px', alignSelf: 'flex-end', color: 'var(--text-secondary)', fontSize: '0.75rem' }}>
                    <Calendar size={12} /> {t.created_at.split(" ")[0]}
                  </span>
                </div>

                <div 
                  className="glow-primary"
                  style={{ 
                    width: '56px', height: '56px', borderRadius: '50%', 
                    background: 'hsla(var(--primary), 1)', display: 'flex', 
                    alignItems: 'center', justifyContent: 'center', color: '#fff' 
                  }}
                >
                  <Play size={24} fill="currentColor" style={{ marginLeft: '4px' }} />
                </div>
              </div>

              {/* Informações */}
              <div style={{ padding: '16px', display: 'flex', flexDirection: 'column', gap: '12px', flex: 1, justifyContent: 'space-between' }}>
                <div>
                  <h4 style={{ fontSize: '0.95rem', fontWeight: 600, marginBottom: '6px', lineHeight: '1.4' }}>
                    {t.theme}
                  </h4>
                  <p style={{ color: 'var(--text-muted)', fontSize: '0.75rem' }} className="font-mono">
                    ID da tarefa: #{t.id}
                  </p>
                </div>

                {/* Status das Redes Sociais */}
                <div style={{ borderTop: '1px solid var(--glass-border)', paddingTop: '12px' }}>
                  <span style={{ fontSize: '0.75rem', color: 'var(--text-secondary)', fontWeight: 600, display: 'block', marginBottom: '8px' }}>
                    Status de Publicação:
                  </span>
                  <div style={{ display: 'flex', flexDirection: 'column', gap: '6px' }}>
                    {Object.keys(pubStatus).length > 0 ? (
                      Object.entries(pubStatus).map(([network, status]) => (
                        <div key={network} style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', fontSize: '0.75rem' }}>
                          <span style={{ color: 'var(--text-secondary)' }}>{network}</span>
                          {status === 'success' ? (
                            <span style={{ color: 'var(--status-completed)', display: 'flex', alignItems: 'center', gap: '4px' }}>
                              <CheckCircle size={12} /> Publicado
                            </span>
                          ) : (
                            <span style={{ color: 'var(--status-pending)', display: 'flex', alignItems: 'center', gap: '4px' }} title="Clique para baixar e postar manualmente">
                              <ShieldAlert size={12} /> Backup n8n
                            </span>
                          )}
                        </div>
                      ))
                    ) : (
                      <span style={{ fontSize: '0.75rem', color: 'var(--text-muted)', fontStyle: 'italic' }}>
                        Apenas salvo localmente.
                      </span>
                    )}
                  </div>
                </div>
              </div>
            </div>
          );
        })}

        {tasks.length === 0 && (
          <div className="glass" style={{ gridColumn: '1 / -1', padding: '40px', textAlign: 'center', borderRadius: '12px' }}>
            <p style={{ color: 'var(--text-secondary)' }}>Nenhum vídeo concluído na biblioteca ainda. Vá até aba Nichos e crie um!</p>
          </div>
        )}
      </div>

      {/* Modal Overlay para player de vídeo */}
      {playingVideo && (
        <div 
          onClick={() => setPlayingVideo(null)}
          style={{ 
            position: 'fixed', inset: 0, background: 'rgba(0,0,0,0.85)', 
            backdropFilter: 'blur(8px)', zIndex: 1000, display: 'flex', 
            alignItems: 'center', justifyContent: 'center', padding: '20px' 
          }}
        >
          <div 
            onClick={(e) => e.stopPropagation()}
            style={{ 
              width: '400px', height: '711px', borderRadius: '16px', 
              overflow: 'hidden', border: '1px solid var(--glass-border)',
              background: '#000', boxShadow: '0 0 50px rgba(139, 92, 246, 0.3)'
            }}
          >
            <video 
              src={playingVideo} 
              controls 
              autoPlay 
              style={{ width: '100%', height: '100%', objectFit: 'cover' }}
            />
          </div>
        </div>
      )}
    </div>
  );
}
