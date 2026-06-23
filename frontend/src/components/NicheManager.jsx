import React, { useState, useEffect } from 'react';
import { Plus, Trash2, Edit2, Play, CheckCircle, Video, Music, Type, Clock } from 'lucide-react';

const VOICES = [
  { id: 'pf_dora', name: 'Dora (Mulher - PT-BR)', lang: 'p' },
  { id: 'pm_alex', name: 'Alex (Homem - PT-BR)', lang: 'p' },
  { id: 'pm_santa', name: 'Papai Noel (Homem - PT-BR)', lang: 'p' },
  { id: 'af_bella', name: 'Bella (Mulher - Inglês)', lang: 'a' },
  { id: 'am_adam', name: 'Adam (Homem - Inglês)', lang: 'a' },
  { id: 'bf_emma', name: 'Emma (Mulher - Britânico)', lang: 'b' },
  { id: 'bm_george', name: 'George (Homem - Britânico)', lang: 'b' }
];

export default function NicheManager({ onTriggerTask }) {
  const [profiles, setProfiles] = useState([]);
  const [editingProfile, setEditingProfile] = useState(null);
  const [showForm, setShowForm] = useState(false);
  
  // Form State
  const [name, setName] = useState('');
  const [systemPrompt, setSystemPrompt] = useState('');
  const [voiceName, setVoiceName] = useState('pf_dora');
  const [fontColor, setFontColor] = useState('#FFFF00');
  const [fontSize, setFontSize] = useState(46);
  const [scheduleInterval, setScheduleInterval] = useState(24);
  const [publishTiktok, setPublishTiktok] = useState(false);
  const [publishInstagram, setPublishInstagram] = useState(false);
  const [publishYoutube, setPublishYoutube] = useState(true);

  // UGC State Fields
  const [videoStyle, setVideoStyle] = useState('slideshow');
  const [influencerAvatarId, setInfluencerAvatarId] = useState('');
  const [productImagePath, setProductImagePath] = useState('');
  const [productImagePreview, setProductImagePreview] = useState('');
  const [influencers, setInfluencers] = useState([]);
  const [isUploadingProduct, setIsUploadingProduct] = useState(false);
  const [authStatusMessage, setAuthStatusMessage] = useState('');

  const [loading, setLoading] = useState(false);

  const fetchProfiles = async () => {
    try {
      const res = await fetch('http://localhost:8000/api/profiles');
      const data = await res.json();
      setProfiles(data);
    } catch (err) {
      console.error("Erro ao carregar nichos:", err);
    }
  };

  const fetchInfluencers = async () => {
    try {
      const res = await fetch('http://localhost:8000/api/influencers');
      const data = await res.json();
      setInfluencers(data);
    } catch (err) {
      console.error("Erro ao carregar apresentadoras:", err);
    }
  };

  useEffect(() => {
    fetchProfiles();
    fetchInfluencers();
  }, []);

  const resetForm = () => {
    setName('');
    setSystemPrompt('');
    setVoiceName('pf_dora');
    setFontColor('#FFFF00');
    setFontSize(46);
    setScheduleInterval(24);
    setPublishTiktok(false);
    setPublishInstagram(false);
    setPublishYoutube(true);
    setVideoStyle('slideshow');
    setInfluencerAvatarId('');
    setProductImagePath('');
    setProductImagePreview('');
    setAuthStatusMessage('');
    setEditingProfile(null);
    setShowForm(false);
  };

  const handleEdit = (p) => {
    setEditingProfile(p.id);
    setName(p.name);
    setSystemPrompt(p.system_prompt || '');
    setVoiceName(p.voice_name || 'pf_dora');
    setFontColor(p.font_color || '#FFFF00');
    setFontSize(p.font_size || 46);
    setScheduleInterval(p.schedule_interval || 24);
    setPublishTiktok(p.publish_tiktok === 1);
    setPublishInstagram(p.publish_instagram === 1);
    setPublishYoutube(p.publish_youtube === 1);
    setVideoStyle(p.video_style || 'slideshow');
    setInfluencerAvatarId(p.influencer_avatar_id || '');
    setProductImagePath(p.product_image_path || '');
    setProductImagePreview(p.product_image_path ? `http://localhost:8000${p.product_image_path}` : '');
    setAuthStatusMessage('');
    setShowForm(true);
  };

  const handleProductUpload = async (e) => {
    const file = e.target.files[0];
    if (!file) return;
    
    setIsUploadingProduct(true);
    const formData = new FormData();
    formData.append('file', file);
    
    try {
      const res = await fetch('http://localhost:8000/api/upload_product', {
        method: 'POST',
        body: formData
      });
      const data = await res.json();
      if (res.ok && data.success) {
        setProductImagePath(data.url);
        setProductImagePreview(`http://localhost:8000${data.url}`);
      }
    } catch (err) {
      console.error("Erro ao subir imagem do produto:", err);
    } finally {
      setIsUploadingProduct(false);
    }
  };

  const handleYoutubeAuth = async () => {
    if (!editingProfile) {
      alert("Por favor, salve o perfil antes de vincular o canal do YouTube.");
      return;
    }
    setAuthStatusMessage("Abrindo navegador para login do Google no seu computador...");
    try {
      const res = await fetch(`http://localhost:8000/api/profiles/${editingProfile}/youtube/auth`, {
        method: 'POST'
      });
      const data = await res.json();
      if (res.ok && data.success) {
        setAuthStatusMessage("✅ Canal do YouTube Shorts vinculado com sucesso!");
      } else {
        setAuthStatusMessage(`⚠️ Falha: ${data.message || data.error}`);
      }
    } catch (err) {
      setAuthStatusMessage("Erro de rede ao autenticar no YouTube.");
    }
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setLoading(true);
    const payload = {
      name,
      system_prompt: systemPrompt,
      voice_name: voiceName,
      font_color: fontColor,
      font_size: parseInt(fontSize) || 46,
      schedule_interval: parseInt(scheduleInterval) || 24,
      publish_tiktok: publishTiktok,
      publish_instagram: publishInstagram,
      publish_youtube: publishYoutube,
      video_style: videoStyle,
      influencer_avatar_id: influencerAvatarId ? parseInt(influencerAvatarId) : null,
      product_image_path: productImagePath
    };

    try {
      let url = 'http://localhost:8000/api/profiles';
      let method = 'POST';

      if (editingProfile) {
        url = `http://localhost:8000/api/profiles/${editingProfile}`;
        method = 'PUT';
      }

      const res = await fetch(url, {
        method,
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
      });

      if (res.ok) {
        fetchProfiles();
        resetForm();
      }
    } catch (err) {
      console.error("Erro ao salvar perfil:", err);
    } finally {
      setLoading(false);
    }
  };

  const handleDelete = async (id) => {
    if (!window.confirm("Deseja realmente excluir este perfil de nicho?")) return;
    try {
      const res = await fetch(`http://localhost:8000/api/profiles/${id}`, {
        method: 'DELETE'
      });
      if (res.ok) fetchProfiles();
    } catch (err) {
      console.error("Erro ao deletar perfil:", err);
    }
  };

  const handleManualTrigger = async (pId) => {
    const theme = prompt("Digite o tema para este vídeo (ex: Curiosidades sobre Saturno):");
    if (!theme) return;
    
    try {
      const res = await fetch('http://localhost:8000/api/tasks/generate', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ profile_id: pId, theme })
      });
      if (res.ok) {
        const data = await res.json();
        onTriggerTask(data.task_id);
      }
    } catch (err) {
      console.error("Erro ao disparar geração:", err);
    }
  };

  return (
    <div style={{ display: 'grid', gridTemplateColumns: '1fr', gap: '24px' }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
        <div>
          <h2 style={{ fontSize: '1.5rem', fontWeight: 600 }}>Perfis de Nicho</h2>
          <p style={{ color: 'var(--text-secondary)', fontSize: '0.9rem' }}>Gerencie suas campanhas de automação separadas por temas e canais.</p>
        </div>
        {!showForm && (
          <button 
            onClick={() => setShowForm(true)}
            className="glass glow-primary"
            style={{ 
              display: 'flex', alignItems: 'center', gap: '8px', padding: '10px 16px', 
              borderRadius: '8px', cursor: 'pointer', fontWeight: 500, color: '#fff' 
            }}
          >
            <Plus size={16} /> Novo Nicho
          </button>
        )}
      </div>

      {showForm && (
        <form onSubmit={handleSubmit} className="glass" style={{ padding: '24px', borderRadius: '12px', display: 'flex', flexDirection: 'column', gap: '16px' }}>
          <h3 style={{ fontSize: '1.2rem', fontWeight: 600 }}>{editingProfile ? "Editar Perfil" : "Criar Novo Perfil"}</h3>
          
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '16px' }}>
            <div style={{ display: 'flex', flexDirection: 'column', gap: '6px' }}>
              <label style={{ fontSize: '0.85rem', color: 'var(--text-secondary)' }}>Nome do Nicho</label>
              <input 
                type="text" 
                value={name} 
                onChange={(e) => setName(e.target.value)} 
                required 
                placeholder="Ex: Filosofia Estóica, Curiosidades do Espaço"
                style={{ background: 'var(--bg-tertiary)', border: '1px solid var(--glass-border)', padding: '10px', borderRadius: '6px', color: '#fff' }}
              />
            </div>
            
            <div style={{ display: 'flex', flexDirection: 'column', gap: '6px' }}>
              <label style={{ fontSize: '0.85rem', color: 'var(--text-secondary)' }}>Voz do Narrador (Kokoro local)</label>
              <select 
                value={voiceName} 
                onChange={(e) => setVoiceName(e.target.value)}
                style={{ background: 'var(--bg-tertiary)', border: '1px solid var(--glass-border)', padding: '10px', borderRadius: '6px', color: '#fff' }}
              >
                {VOICES.map(v => (
                  <option key={v.id} value={v.id}>{v.name}</option>
                ))}
              </select>
            </div>
          </div>

          <div style={{ display: 'flex', flexDirection: 'column', gap: '6px' }}>
            <label style={{ fontSize: '0.85rem', color: 'var(--text-secondary)' }}>Diretriz de Roteiro (System Prompt)</label>
            <textarea 
              value={systemPrompt} 
              onChange={(e) => setSystemPrompt(e.target.value)} 
              rows={3} 
              placeholder="Instruções para o roteirista (ex: Crie reflexões sobre autocontrole em tom calmo e inspirador...)"
              style={{ background: 'var(--bg-tertiary)', border: '1px solid var(--glass-border)', padding: '10px', borderRadius: '6px', color: '#fff', resize: 'vertical' }}
            />
          </div>

          {/* Configurações UGC de Estilo de Vídeo */}
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '16px', borderTop: '1px solid var(--glass-border)', paddingTop: '16px' }}>
            <div style={{ display: 'flex', flexDirection: 'column', gap: '6px' }}>
              <label style={{ fontSize: '0.85rem', color: 'var(--text-secondary)' }}>Estilo do Vídeo do Nicho</label>
              <select 
                value={videoStyle} 
                onChange={(e) => setVideoStyle(e.target.value)}
                style={{ background: 'var(--bg-tertiary)', border: '1px solid var(--glass-border)', padding: '10px', borderRadius: '6px', color: '#fff' }}
              >
                <option value="slideshow">Slideshow Dinâmico (Imagens + Legenda)</option>
                <option value="ugc_avatar">Influenciadora de IA UGC (Avatar falante + Produto)</option>
              </select>
            </div>

            {videoStyle === 'ugc_avatar' && (
              <div style={{ display: 'flex', flexDirection: 'column', gap: '6px' }}>
                <label style={{ fontSize: '0.85rem', color: 'var(--text-secondary)' }}>Apresentadora de IA</label>
                <select 
                  value={influencerAvatarId} 
                  onChange={(e) => setInfluencerAvatarId(e.target.value)}
                  required={videoStyle === 'ugc_avatar'}
                  style={{ background: 'var(--bg-tertiary)', border: '1px solid var(--glass-border)', padding: '10px', borderRadius: '6px', color: '#fff' }}
                >
                  <option value="">Selecione a influencer...</option>
                  {influencers.map(i => (
                    <option key={i.id} value={i.id}>{i.name}</option>
                  ))}
                </select>
              </div>
            )}
          </div>

          {videoStyle === 'ugc_avatar' && (
            <div style={{ display: 'flex', flexDirection: 'column', gap: '6px', borderBottom: '1px solid var(--glass-border)', paddingBottom: '16px' }}>
              <label style={{ fontSize: '0.85rem', color: 'var(--text-secondary)' }}>Foto do Produto Padrão da Campanha</label>
              <div style={{ display: 'flex', gap: '12px', alignItems: 'center' }}>
                <label style={{
                  flex: 1, border: '1px dashed var(--glass-border)', borderRadius: '6px', padding: '10px',
                  textAlign: 'center', cursor: 'pointer', background: 'rgba(0,0,0,0.15)', display: 'block', fontSize: '0.85rem'
                }} className="glass-interactive">
                  {isUploadingProduct ? "Carregando..." : "Escolher foto do produto"}
                  <input type="file" accept="image/*" onChange={handleProductUpload} style={{ display: 'none' }} />
                </label>
                {productImagePreview && (
                  <div style={{ width: '40px', height: '40px', borderRadius: '6px', overflow: 'hidden', border: '1px solid var(--glass-border)' }}>
                    <img src={productImagePreview} alt="" style={{ width: '100%', height: '100%', objectFit: 'cover' }} />
                  </div>
                )}
              </div>
            </div>
          )}

          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr 1fr', gap: '16px' }}>
            <div style={{ display: 'flex', flexDirection: 'column', gap: '6px' }}>
              <label style={{ display: 'flex', alignItems: 'center', gap: '6px', fontSize: '0.85rem', color: 'var(--text-secondary)' }}>
                <Type size={14} /> Cor da Legenda
              </label>
              <input 
                type="color" 
                value={fontColor} 
                onChange={(e) => setFontColor(e.target.value)}
                style={{ background: 'var(--bg-tertiary)', border: '1px solid var(--glass-border)', padding: '4px', borderRadius: '6px', width: '100%', height: '40px', cursor: 'pointer' }}
              />
            </div>

            <div style={{ display: 'flex', flexDirection: 'column', gap: '6px' }}>
              <label style={{ display: 'flex', alignItems: 'center', gap: '6px', fontSize: '0.85rem', color: 'var(--text-secondary)' }}>
                Tamanho da Fonte
              </label>
              <input 
                type="number" 
                value={fontSize} 
                onChange={(e) => setFontSize(e.target.value)} 
                min={20} 
                max={100}
                style={{ background: 'var(--bg-tertiary)', border: '1px solid var(--glass-border)', padding: '10px', borderRadius: '6px', color: '#fff' }}
              />
            </div>

            <div style={{ display: 'flex', flexDirection: 'column', gap: '6px' }}>
              <label style={{ display: 'flex', alignItems: 'center', gap: '6px', fontSize: '0.85rem', color: 'var(--text-secondary)' }}>
                <Clock size={14} /> Intervalo de Postagem (Horas)
              </label>
              <input 
                type="number" 
                value={scheduleInterval} 
                onChange={(e) => setScheduleInterval(e.target.value)} 
                min={1}
                style={{ background: 'var(--bg-tertiary)', border: '1px solid var(--glass-border)', padding: '10px', borderRadius: '6px', color: '#fff' }}
              />
            </div>
          </div>

          <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
            <label style={{ fontSize: '0.85rem', color: 'var(--text-secondary)' }}>Canais de Distribuição Simultânea</label>
            <div style={{ display: 'flex', gap: '24px', padding: '10px 0' }}>
              <label style={{ display: 'flex', alignItems: 'center', gap: '8px', cursor: 'pointer' }}>
                <input type="checkbox" checked={publishYoutube} onChange={(e) => setPublishYoutube(e.target.checked)} />
                <span>YouTube Shorts</span>
              </label>
              <label style={{ display: 'flex', alignItems: 'center', gap: '8px', cursor: 'pointer' }}>
                <input type="checkbox" checked={publishTiktok} onChange={(e) => setPublishTiktok(e.target.checked)} />
                <span>TikTok</span>
              </label>
              <label style={{ display: 'flex', alignItems: 'center', gap: '8px', cursor: 'pointer' }}>
                <input type="checkbox" checked={publishInstagram} onChange={(e) => setPublishInstagram(e.target.checked)} />
                <span>Instagram Reels</span>
              </label>
            </div>
          </div>

          {publishYoutube && editingProfile && (
            <div style={{ borderTop: '1px solid var(--glass-border)', paddingTop: '16px', display: 'flex', flexDirection: 'column', gap: '8px' }}>
              <label style={{ fontSize: '0.85rem', color: 'var(--text-secondary)' }}>Vincular Canal do YouTube</label>
              <div style={{ display: 'flex', alignItems: 'center', gap: '16px' }}>
                <button
                  type="button"
                  onClick={handleYoutubeAuth}
                  className="glass-interactive"
                  style={{
                    background: 'rgba(239, 68, 68, 0.1)', border: '1px solid rgba(239, 68, 68, 0.3)',
                    color: '#f87171', padding: '10px 20px', borderRadius: '6px', cursor: 'pointer',
                    fontSize: '0.85rem', fontWeight: 600
                  }}
                >
                  Conectar Canal do YouTube Shorts
                </button>
                {authStatusMessage && (
                  <span style={{ fontSize: '0.85rem', color: 'var(--text-secondary)' }}>{authStatusMessage}</span>
                )}
              </div>
            </div>
          )}

          <div style={{ display: 'flex', gap: '12px', justifyContent: 'flex-end', marginTop: '10px' }}>
            <button 
              type="button" 
              onClick={resetForm} 
              style={{ background: 'transparent', border: '1px solid var(--glass-border)', color: '#fff', padding: '10px 20px', borderRadius: '6px', cursor: 'pointer' }}
            >
              Cancelar
            </button>
            <button 
              type="submit" 
              disabled={loading}
              className="glow-primary"
              style={{ background: 'hsla(var(--primary), 1)', border: 'none', color: '#fff', padding: '10px 24px', borderRadius: '6px', cursor: 'pointer', fontWeight: 500 }}
            >
              {loading ? "Salvando..." : "Salvar Nicho"}
            </button>
          </div>
        </form>
      )}

      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(320px, 1fr))', gap: '20px' }}>
        {profiles.map(p => (
          <div key={p.id} className="glass glass-interactive" style={{ padding: '20px', borderRadius: '12px', display: 'flex', flexDirection: 'column', justifyContent: 'space-between', minHeight: '220px' }}>
            <div>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '8px' }}>
                <h4 style={{ fontSize: '1.2rem', fontWeight: 600 }}>{p.name}</h4>
                <div style={{ display: 'flex', gap: '8px', alignItems: 'center' }}>
                  <span style={{
                    fontSize: '0.7rem', padding: '2px 6px', borderRadius: '4px', fontWeight: 600,
                    background: p.video_style === 'ugc_avatar' ? 'rgba(139, 92, 246, 0.15)' : 'rgba(6, 182, 212, 0.15)',
                    color: p.video_style === 'ugc_avatar' ? 'hsla(var(--primary), 1)' : 'hsla(var(--secondary), 1)'
                  }}>
                    {p.video_style === 'ugc_avatar' ? 'UGC AI' : 'Slides'}
                  </span>
                  <button onClick={() => handleEdit(p)} style={{ background: 'none', border: 'none', color: 'var(--text-secondary)', cursor: 'pointer' }} title="Editar">
                    <Edit2 size={14} />
                  </button>
                  <button onClick={() => handleDelete(p.id)} style={{ background: 'none', border: 'none', color: 'var(--status-failed)', cursor: 'pointer' }} title="Excluir">
                    <Trash2 size={14} />
                  </button>
                </div>
              </div>

              <p style={{ color: 'var(--text-secondary)', fontSize: '0.85rem', marginBottom: '16px', display: '-webkit-box', WebkitLineClamp: 3, WebkitBoxOrient: 'vertical', overflow: 'hidden' }}>
                {p.system_prompt || "Nenhuma diretriz configurada."}
              </p>
            </div>

            <div>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', padding: '8px 0', borderBottom: '1px solid var(--glass-border)', marginBottom: '12px', fontSize: '0.8rem', color: 'var(--text-muted)' }}>
                <span>Voz: {VOICES.find(v => v.id === p.voice_name)?.name.split(" ")[0] || p.voice_name}</span>
                <span>Fila: {p.schedule_interval}h</span>
              </div>

              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                <div style={{ display: 'flex', gap: '8px' }}>
                  {p.publish_youtube === 1 && <span style={{ background: 'rgba(239,68,68,0.15)', color: '#ef4444', padding: '4px 8px', borderRadius: '4px', fontSize: '0.75rem', fontWeight: 500 }}>YT</span>}
                  {p.publish_tiktok === 1 && <span style={{ background: 'rgba(255,255,255,0.1)', color: '#fff', padding: '4px 8px', borderRadius: '4px', fontSize: '0.75rem', fontWeight: 500 }}>TT</span>}
                  {p.publish_instagram === 1 && <span style={{ background: 'rgba(236,72,153,0.15)', color: '#ec4899', padding: '4px 8px', borderRadius: '4px', fontSize: '0.75rem', fontWeight: 500 }}>IG</span>}
                </div>

                <button 
                  onClick={() => handleManualTrigger(p.id)}
                  style={{ 
                    display: 'flex', alignItems: 'center', gap: '6px', background: 'hsla(var(--secondary), 0.15)', 
                    border: '1px solid hsla(var(--secondary), 0.3)', color: 'hsla(var(--secondary), 1)', 
                    padding: '6px 12px', borderRadius: '6px', cursor: 'pointer', fontSize: '0.85rem', fontWeight: 500 
                  }}
                >
                  <Play size={12} fill="currentColor" /> Criar Vídeo
                </button>
              </div>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
