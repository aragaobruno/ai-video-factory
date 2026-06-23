import React, { useState, useEffect, useRef } from 'react';
import { Sparkles, Upload, Play, Download, Loader2, Video, Terminal, MessageSquare, Mic, Shield, FileVideo, Layers, AlertCircle } from 'lucide-react';

const AGENT_ICONS = {
  "Roteirista": <MessageSquare size={14} />,
  "Voz": <Mic size={14} />,
  "Legenda": <Terminal size={14} />,
  "Arte": <Sparkles size={14} />,
  "Influenciador": <FileVideo size={14} />,
  "Editor": <Layers size={14} />,
  "Publicador": <Shield size={14} />,
  "Sistema": <AlertCircle size={14} />
};

export default function UgcStudio({ socketMessage }) {
  // Step 1: Apresentadora
  const [influencerPrompt, setInfluencerPrompt] = useState('25yo beautiful Brazilian woman with wavy brown hair, smiling, wearing a simple t-shirt, studio background');
  const [portraitUrl, setPortraitUrl] = useState('');
  const [isGeneratingPortrait, setIsGeneratingPortrait] = useState(false);
  const [presets, setPresets] = useState([]);
  
  // Step 2: Produto e Vídeo
  const [productFile, setProductFile] = useState(null);
  const [productPreview, setProductPreview] = useState(null);
  const [scriptText, setScriptText] = useState('Gente, olhem só esse produto incrível que acabou de chegar! Estou usando todos os dias e já percebi resultados maravilhosos. O link está aqui no carrinho laranja do TikTok Shop, aproveitem!');
  const [visualPrompt, setVisualPrompt] = useState('gravando no quarto com iluminação natural, segurando o produto bem perto da tela');
  
  // Status da Fila
  const [isGeneratingVideo, setIsGeneratingVideo] = useState(false);
  const [activeTaskId, setActiveTaskId] = useState(null);
  const [logs, setLogs] = useState([]);
  const [videoUrl, setVideoUrl] = useState('');
  const [errorMessage, setErrorMessage] = useState('');

  const terminalEndRef = useRef(null);

  // Carregar presets ao montar
  const fetchPresets = async () => {
    try {
      const res = await fetch('http://localhost:8000/api/influencers');
      const data = await res.json();
      setPresets(data);
    } catch (err) {
      console.error("Erro ao buscar templates de apresentadoras:", err);
    }
  };

  useEffect(() => {
    fetchPresets();
  }, []);

  // Monitorar logs por WebSocket
  useEffect(() => {
    if (socketMessage && activeTaskId) {
      if (socketMessage.task_id === activeTaskId) {
        if (socketMessage.type === 'log') {
          setLogs(prev => [...prev, socketMessage]);
        } else if (socketMessage.type === 'task_completed') {
          setIsGeneratingVideo(false);
          setVideoUrl(`http://localhost:8000${socketMessage.video_url}`);
          // Buscar logs finais
          fetchLogs(activeTaskId);
        } else if (socketMessage.type === 'task_failed') {
          setIsGeneratingVideo(false);
          setErrorMessage(socketMessage.error || "Ocorreu uma falha no processamento.");
        }
      }
    }
  }, [socketMessage, activeTaskId]);

  useEffect(() => {
    terminalEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [logs]);

  const fetchLogs = async (taskId) => {
    try {
      const res = await fetch(`http://localhost:8000/api/tasks/${taskId}/logs`);
      const data = await res.json();
      setLogs(data);
    } catch (err) {
      console.error(err);
    }
  };

  // Gerar Retrato (Etapa 1)
  const handleGeneratePortrait = async () => {
    if (!influencerPrompt) return;
    setIsGeneratingPortrait(true);
    setErrorMessage('');
    try {
      const res = await fetch('http://localhost:8000/api/ugc/generate_portrait', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ prompt: influencerPrompt })
      });
      const data = await res.json();
      if (res.ok && data.success) {
        const fullUrl = data.portrait_url.startsWith('http') ? data.portrait_url : `http://localhost:8000${data.portrait_url}`;
        setPortraitUrl(fullUrl);
      } else {
        setErrorMessage(data.detail || "Falha ao gerar o retrato.");
      }
    } catch (err) {
      setErrorMessage("Erro de rede ao gerar o retrato.");
    } finally {
      setIsGeneratingPortrait(false);
    }
  };

  // Upload próprio de retrato
  const handlePortraitUpload = (e) => {
    const file = e.target.files[0];
    if (file) {
      // Simular envio de imagem mestre
      const reader = new FileReader();
      reader.onloadend = () => {
        setPortraitUrl(reader.result); // Base64 como URL local
      };
      reader.readAsDataURL(file);
    }
  };

  // Selecionar preset
  const handleSelectPreset = (p) => {
    setPortraitUrl(`http://localhost:8000${p.master_image_path}`);
    if (p.prompt_description) {
      setInfluencerPrompt(p.prompt_description);
    }
  };

  // Carregar produto
  const handleProductFileChange = (e) => {
    const file = e.target.files[0];
    if (file) {
      setProductFile(file);
      setProductPreview(URL.createObjectURL(file));
    }
  };

  // Gerar Vídeo UGC (Etapa 2)
  const handleGenerateVideo = async () => {
    if (!portraitUrl) {
      setErrorMessage("Por favor, gere ou selecione uma apresentadora primeiro (Etapa 1).");
      return;
    }
    if (!scriptText) {
      setErrorMessage("Digite o roteiro da fala que a influenciadora irá narrar.");
      return;
    }

    setIsGeneratingVideo(true);
    setVideoUrl('');
    setLogs([]);
    setErrorMessage('');

    const formData = new FormData();
    formData.append('portrait_url', portraitUrl);
    formData.append('script_text', scriptText);
    formData.append('visual_prompt', visualPrompt);
    if (productFile) {
      formData.append('product_file', productFile);
    }

    try {
      const res = await fetch('http://localhost:8000/api/ugc/generate_video_manual', {
        method: 'POST',
        body: formData
      });
      const data = await res.json();
      if (res.ok && data.success) {
        setActiveTaskId(data.task_id);
        setLogs([{
          agent_name: 'Sistema',
          message: 'Tarefa manual UGC enviada para a fila de execução da GPU local...',
          level: 'INFO'
        }]);
      } else {
        setErrorMessage(data.detail || "Erro ao enfileirar o processamento do vídeo.");
        setIsGeneratingVideo(false);
      }
    } catch (err) {
      setErrorMessage("Erro de rede ao disparar o vídeo.");
      setIsGeneratingVideo(false);
    }
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '32px' }}>
      
      {/* Mensagem de Erro Geral */}
      {errorMessage && (
        <div className="glass" style={{
          padding: '16px 24px', borderRadius: '12px', borderLeft: '4px solid var(--status-failed)',
          background: 'rgba(239, 68, 68, 0.06)', display: 'flex', alignItems: 'center', gap: '12px', color: '#fda4af'
        }}>
          <AlertCircle size={20} style={{ color: 'var(--status-failed)' }} />
          <div>
            <h4 style={{ fontWeight: 600 }}>Alerta do Sistema</h4>
            <p style={{ fontSize: '0.85rem' }}>{errorMessage}</p>
          </div>
        </div>
      )}

      {/* Grid Principal: Duas Colunas */}
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '32px' }}>
        
        {/* Coluna 1: Etapa 1 - Geração da Apresentadora */}
        <div className="glass" style={{ borderRadius: '16px', padding: '24px', display: 'flex', flexDirection: 'column', gap: '20px' }}>
          <div>
            <span style={{ fontSize: '0.75rem', fontWeight: 600, color: 'hsla(var(--primary), 1)', textTransform: 'uppercase', letterSpacing: '0.05em' }}>
              Etapa 1
            </span>
            <h2 style={{ fontSize: '1.25rem', fontWeight: 700, marginTop: '4px' }}>
              Configurar Apresentadora de IA
            </h2>
            <p style={{ fontSize: '0.85rem', color: 'var(--text-secondary)' }}>
              Descreva as características visuais da influenciadora para gerarmos a imagem no ComfyUI, escolha um modelo de exemplo ou envie a sua.
            </p>
          </div>

          {/* Preset Grid */}
          <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
            <span style={{ fontSize: '0.8rem', fontWeight: 600, color: 'var(--text-secondary)' }}>Modelos Disponíveis (Preservação de Rosto)</span>
            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '12px' }}>
              {presets.map(p => (
                <div 
                  key={p.id}
                  onClick={() => handleSelectPreset(p)}
                  className="glass-interactive"
                  style={{
                    padding: '12px', borderRadius: '10px', cursor: 'pointer', display: 'flex', alignItems: 'center', gap: '10px',
                    borderColor: portraitUrl.includes(p.master_image_path) ? 'hsla(var(--primary), 0.6)' : 'var(--glass-border)',
                    background: portraitUrl.includes(p.master_image_path) ? 'rgba(139, 92, 246, 0.08)' : 'rgba(255,255,255,0.01)'
                  }}
                >
                  <div style={{
                    width: '40px', height: '40px', borderRadius: '8px', overflow: 'hidden', backgroundColor: 'var(--bg-tertiary)',
                    display: 'flex', alignItems: 'center', justifyContent: 'center'
                  }}>
                    {p.master_image_path ? (
                      <img src={`http://localhost:8000${p.master_image_path}`} alt="" style={{ width: '100%', height: '100%', objectFit: 'cover' }} 
                           onError={(e) => { e.target.style.display = 'none'; }} />
                    ) : <Video size={16} />}
                  </div>
                  <div>
                    <h4 style={{ fontSize: '0.85rem', fontWeight: 600 }}>{p.name}</h4>
                    <span style={{ fontSize: '0.7rem', color: 'var(--text-muted)' }}>Identidade Fixa</span>
                  </div>
                </div>
              ))}
            </div>
          </div>

          <div style={{ borderTop: '1px solid var(--glass-border)', margin: '10px 0' }}></div>

          {/* Prompt Input */}
          <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
            <label style={{ fontSize: '0.85rem', fontWeight: 500 }}>Descrever Visual da Influenciadora (Prompt)</label>
            <textarea
              value={influencerPrompt}
              onChange={(e) => setInfluencerPrompt(e.target.value)}
              rows={3}
              placeholder="Ex: 25yo beautiful blonde Brazilian woman, curly hair, smile, green eyes..."
              style={{
                width: '100%', background: 'rgba(0,0,0,0.2)', border: '1px solid var(--glass-border)', borderRadius: '8px',
                padding: '12px', color: '#fff', fontSize: '0.9rem', outline: 'none', resize: 'none'
              }}
            />
          </div>

          {/* Botoes de Ação Retrato */}
          <div style={{ display: 'flex', gap: '12px' }}>
            <button
              onClick={handleGeneratePortrait}
              disabled={isGeneratingPortrait}
              className="glow-primary"
              style={{
                flex: 1, background: 'linear-gradient(135deg, hsla(var(--primary), 1), hsla(var(--secondary), 1))',
                color: '#fff', border: 'none', borderRadius: '8px', padding: '12px', fontWeight: 600, fontSize: '0.9rem',
                cursor: 'pointer', display: 'flex', alignItems: 'center', justifyContent: 'center', gap: '8px', transition: 'all 0.2s'
              }}
            >
              {isGeneratingPortrait ? (
                <>
                  <Loader2 size={16} className="anim-spin-slow" />
                  Gerando na GPU...
                </>
              ) : (
                <>
                  <Sparkles size={16} />
                  Criar Apresentadora
                </>
              )}
            </button>

            <label style={{
              background: 'rgba(255,255,255,0.04)', border: '1px solid var(--glass-border)', color: '#fff',
              borderRadius: '8px', padding: '12px 20px', fontWeight: 500, fontSize: '0.9rem', cursor: 'pointer',
              display: 'flex', alignItems: 'center', gap: '8px', transition: 'all 0.2s'
            }} className="glass-interactive">
              <Upload size={16} />
              Enviar Foto
              <input type="file" accept="image/*" onChange={handlePortraitUpload} style={{ display: 'none' }} />
            </label>
          </div>

          {/* Preview da Apresentadora */}
          {portraitUrl && (
            <div style={{ display: 'flex', flexDirection: 'column', gap: '8px', alignItems: 'center', marginTop: '10px' }}>
              <span style={{ fontSize: '0.8rem', color: 'var(--text-secondary)', alignSelf: 'flex-start' }}>Apresentadora Selecionada / Gerada:</span>
              <div style={{
                width: '240px', height: '360px', borderRadius: '12px', overflow: 'hidden', border: '2px solid hsla(var(--primary), 0.4)',
                boxShadow: '0 0 20px rgba(139, 92, 246, 0.2)', backgroundColor: 'var(--bg-tertiary)', position: 'relative'
              }}>
                <img src={portraitUrl} alt="Portrait Preview" style={{ width: '100%', height: '100%', objectFit: 'cover' }} />
                <div style={{
                  position: 'absolute', bottom: '12px', left: '12px', background: 'rgba(0,0,0,0.6)', backdropFilter: 'blur(4px)',
                  padding: '4px 10px', borderRadius: '4px', fontSize: '0.75rem', fontWeight: 600, color: 'var(--status-completed)'
                }}>
                  Pronta para UGC
                </div>
              </div>
            </div>
          )}
        </div>

        {/* Coluna 2: Etapa 2 - Produto e Roteiro */}
        <div className="glass" style={{ borderRadius: '16px', padding: '24px', display: 'flex', flexDirection: 'column', gap: '20px' }}>
          <div>
            <span style={{ fontSize: '0.75rem', fontWeight: 600, color: 'hsla(var(--secondary), 1)', textTransform: 'uppercase', letterSpacing: '0.05em' }}>
              Etapa 2
            </span>
            <h2 style={{ fontSize: '1.25rem', fontWeight: 700, marginTop: '4px' }}>
              Upload do Produto & Roteiro UGC
            </h2>
            <p style={{ fontSize: '0.85rem', color: 'var(--text-secondary)' }}>
              Suba a imagem do produto que ela vai segurar/vestir, digite o texto em português que ela falará e acione a renderização.
            </p>
          </div>

          {/* Upload de Produto */}
          <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
            <span style={{ fontSize: '0.85rem', fontWeight: 600 }}>Foto do Produto (Roupa, cosmético, eletrônico, etc)</span>
            <div style={{ display: 'flex', gap: '16px', alignItems: 'center' }}>
              <label style={{
                flex: 1, border: '2px dashed var(--glass-border)', borderRadius: '10px', height: '100px',
                display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', gap: '6px',
                cursor: 'pointer', color: 'var(--text-secondary)', transition: 'all 0.2s', background: 'rgba(0,0,0,0.1)'
              }} className="glass-interactive">
                <Upload size={20} />
                <span style={{ fontSize: '0.8rem' }}>{productFile ? productFile.name : "Clique para selecionar foto"}</span>
                <input type="file" accept="image/*" onChange={handleProductFileChange} style={{ display: 'none' }} />
              </label>

              {productPreview && (
                <div style={{ width: '100px', height: '100px', borderRadius: '10px', overflow: 'hidden', border: '1px solid var(--glass-border)', backgroundColor: 'var(--bg-tertiary)' }}>
                  <img src={productPreview} alt="Product Preview" style={{ width: '100%', height: '100%', objectFit: 'cover' }} />
                </div>
              )}
            </div>
          </div>

          {/* Script Text */}
          <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
            <label style={{ fontSize: '0.85rem', fontWeight: 500 }}>Fidelidade da Fala da Apresentadora (Texto)</label>
            <textarea
              value={scriptText}
              onChange={(e) => setScriptText(e.target.value)}
              rows={4}
              placeholder="Insira o texto que a influencer falará no vídeo..."
              style={{
                width: '100%', background: 'rgba(0,0,0,0.2)', border: '1px solid var(--glass-border)', borderRadius: '8px',
                padding: '12px', color: '#fff', fontSize: '0.9rem', outline: 'none', resize: 'none', lineHeight: '1.4'
              }}
            />
            <span style={{ fontSize: '0.75rem', color: 'var(--text-muted)', textAlign: 'right' }}>
              Caracteres: {scriptText.length} (aprox. {Math.round(scriptText.length / 15)}s de duração)
            </span>
          </div>

          {/* Visual Prompt (Visual context) */}
          <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
            <label style={{ fontSize: '0.85rem', fontWeight: 500 }}>Cenário / Detalhes de Vídeo (Prompt Visual)</label>
            <input
              type="text"
              value={visualPrompt}
              onChange={(e) => setVisualPrompt(e.target.value)}
              placeholder="Ex: gravando na sala com ringlight, sorrindo e mostrando frasco"
              style={{
                width: '100%', background: 'rgba(0,0,0,0.2)', border: '1px solid var(--glass-border)', borderRadius: '8px',
                padding: '12px', color: '#fff', fontSize: '0.9rem', outline: 'none'
              }}
            />
          </div>

          {/* Trigger Button */}
          <button
            onClick={handleGenerateVideo}
            disabled={isGeneratingVideo}
            className={isGeneratingVideo ? "" : "anim-pulse-glow"}
            style={{
              width: '100%', background: 'linear-gradient(135deg, hsla(var(--secondary), 1), hsla(var(--accent), 1))',
              color: '#fff', border: 'none', borderRadius: '8px', padding: '14px', fontWeight: 700, fontSize: '0.95rem',
              cursor: isGeneratingVideo ? 'not-allowed' : 'pointer', display: 'flex', alignItems: 'center', justifyContent: 'center', gap: '10px',
              transition: 'all 0.2s', boxShadow: '0 4px 15px rgba(6, 182, 212, 0.2)'
            }}
          >
            {isGeneratingVideo ? (
              <>
                <Loader2 size={18} className="anim-spin-slow" />
                Renderizando Vídeo na GPU...
              </>
            ) : (
              <>
                <Play size={18} />
                Gerar Vídeo UGC Final
              </>
            )}
          </button>
        </div>

      </div>

      {/* Seção Inferior: Terminal de Logs da GPU e Player de Vídeo */}
      {(isGeneratingVideo || logs.length > 0 || videoUrl) && (
        <div style={{ display: 'grid', gridTemplateColumns: '1.2fr 0.8fr', gap: '32px' }}>
          
          {/* Terminal Console */}
          <div className="glass" style={{ borderRadius: '16px', padding: '24px', display: 'flex', flexDirection: 'column', gap: '16px' }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
              <h3 style={{ fontSize: '1.1rem', fontWeight: 600, display: 'flex', alignItems: 'center', gap: '8px' }}>
                <Terminal size={18} style={{ color: 'hsla(var(--secondary), 1)' }} />
                Logs da GPU (Engine Local)
              </h3>
              {activeTaskId && (
                <span className="font-mono" style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>
                  ID da Tarefa: #{activeTaskId}
                </span>
              )}
            </div>

            <div style={{
              background: '#040406', borderRadius: '8px', border: '1px solid rgba(255,255,255,0.05)',
              padding: '16px', height: '240px', overflowY: 'auto', display: 'flex', flexDirection: 'column', gap: '10px'
            }}>
              {logs.map((log, index) => (
                <div key={index} className="font-mono" style={{ fontSize: '0.8rem', display: 'flex', gap: '8px' }}>
                  <span style={{ color: 'var(--text-muted)' }}>
                    [{new Date().toLocaleTimeString()}]
                  </span>
                  <span style={{ color: 'hsla(var(--primary), 1)', display: 'flex', alignItems: 'center', gap: '4px', fontWeight: 600 }}>
                    {AGENT_ICONS[log.agent_name]}
                    {log.agent_name}:
                  </span>
                  <span style={{ color: log.level === 'ERROR' ? 'var(--status-failed)' : '#f8fafc' }}>
                    {log.message}
                  </span>
                </div>
              ))}
              <div ref={terminalEndRef} />
            </div>
          </div>

          {/* Resultado: Player de Vídeo */}
          <div className="glass" style={{ borderRadius: '16px', padding: '24px', display: 'flex', flexDirection: 'column', gap: '16px', alignItems: 'center' }}>
            <h3 style={{ fontSize: '1.1rem', fontWeight: 600, alignSelf: 'flex-start' }}>
              Vídeo Final Renderizado
            </h3>

            {videoUrl ? (
              <div style={{ display: 'flex', flexDirection: 'column', gap: '16px', width: '100%', alignItems: 'center' }}>
                <video
                  src={videoUrl}
                  controls
                  style={{
                    width: '200px', height: '350px', borderRadius: '12px', border: '2px solid hsla(var(--secondary), 0.4)',
                    boxShadow: '0 0 20px rgba(6, 182, 212, 0.2)', backgroundColor: '#000', objectFit: 'cover'
                  }}
                />
                
                <a
                  href={videoUrl}
                  download={`autofactory_ugc_${activeTaskId}.mp4`}
                  className="glass-interactive"
                  style={{
                    display: 'flex', alignItems: 'center', gap: '8px', textDecoration: 'none', color: '#fff',
                    background: 'rgba(255,255,255,0.04)', border: '1px solid var(--glass-border)', padding: '10px 20px',
                    borderRadius: '8px', fontSize: '0.9rem', fontWeight: 600
                  }}
                >
                  <Download size={16} />
                  Baixar Vídeo MP4
                </a>
              </div>
            ) : (
              <div style={{
                width: '200px', height: '350px', borderRadius: '12px', border: '2px dashed var(--glass-border)',
                display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', gap: '12px',
                color: 'var(--text-muted)', fontSize: '0.85rem'
              }}>
                <Loader2 size={32} className={isGeneratingVideo ? "anim-spin-slow" : ""} style={{ color: 'hsla(var(--secondary), 0.6)' }} />
                <span>{isGeneratingVideo ? "Compilando cenas..." : "Aguardando geração"}</span>
              </div>
            )}
          </div>

        </div>
      )}

    </div>
  );
}
