import React, { useState, useEffect } from 'react';
import { Terminal, Shield, Video, RefreshCw, Radio, HardDrive, Sparkles } from 'lucide-react';
import NicheManager from './components/NicheManager';
import AgentMonitor from './components/AgentMonitor';
import VideoGallery from './components/VideoGallery';
import UgcStudio from './components/UgcStudio';

export default function App() {
  const [activeTab, setActiveTab] = useState('agents');
  const [activeTaskId, setActiveTaskId] = useState(null);
  const [wsConnected, setWsConnected] = useState(false);
  const [socketMessage, setSocketMessage] = useState(null);

  // Estabelecer conexão WebSocket com o Backend
  useEffect(() => {
    let ws;
    const connect = () => {
      ws = new WebSocket('ws://localhost:8000/ws');

      ws.onopen = () => {
        setWsConnected(true);
        console.log("Conectado ao WebSocket do AutoFactory!");
      };

      ws.onmessage = (event) => {
        const data = JSON.parse(event.data);
        setSocketMessage(data);

        // Se uma nova tarefa iniciou ou completou, monitora
        if (data.type === 'log' && data.level === 'INFO' && data.message.includes('Iniciando')) {
          setActiveTaskId(data.task_id);
        }
      };

      ws.onclose = () => {
        setWsConnected(false);
        console.log("Conexão WebSocket perdida. Reconectando em 3s...");
        setTimeout(connect, 3000);
      };

      ws.onerror = (err) => {
        console.error("Erro no WebSocket:", err);
        ws.close();
      };
    };

    connect();
    return () => {
      if (ws) ws.close();
    };
  }, []);

  const handleTriggerTask = (taskId) => {
    setActiveTaskId(taskId);
    setActiveTab('agents'); // muda automaticamente para o monitor de logs
  };

  return (
    <div style={{ minHeight: '100vh', display: 'flex', flexDirection: 'column' }}>
      {/* Header Premium */}
      <header className="glass" style={{ 
        borderBottom: '1px solid var(--glass-border)', 
        padding: '16px 40px', 
        display: 'flex', 
        justifyContent: 'space-between', 
        alignItems: 'center',
        position: 'sticky',
        top: 0,
        zIndex: 100
      }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '12px' }}>
          <div className="glow-primary" style={{
            background: 'linear-gradient(135deg, hsla(var(--primary), 1), hsla(var(--secondary), 1))',
            width: '40px', height: '40px', borderRadius: '10px', display: 'flex', alignItems: 'center', justifyContent: 'center', color: '#fff'
          }}>
            <Video size={20} />
          </div>
          <div>
            <h1 translate="no" style={{ fontSize: '1.25rem', fontWeight: 700, letterSpacing: '-0.025em' }}>
              Auto<span className="title-gradient">Factory</span>
            </h1>
            <span style={{ fontSize: '0.75rem', color: 'var(--text-muted)', fontWeight: 500 }} className="font-mono">
              v1.0.0-beta • Motor de Conteúdo Local
            </span>
          </div>
        </div>

        {/* Status das Portas / Conectividade */}
        <div style={{ display: 'flex', gap: '20px', alignItems: 'center' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '6px', fontSize: '0.8rem', color: wsConnected ? 'var(--status-completed)' : 'var(--status-failed)' }}>
            <Radio size={14} className={wsConnected ? "anim-pulse-glow" : ""} />
            <span style={{ fontWeight: 500 }}>{wsConnected ? "Painel Conectado" : "Painel Offline"}</span>
          </div>
          
          <div style={{ display: 'flex', alignItems: 'center', gap: '6px', fontSize: '0.8rem', color: 'var(--status-completed)' }}>
            <HardDrive size={14} />
            <span style={{ fontWeight: 500 }}>GPU: Nvidia CUDA Ativa</span>
          </div>
        </div>
      </header>

      {/* Main Container */}
      <main style={{ flex: 1, padding: '40px', maxWidth: '1400px', width: '100%', margin: '0 auto', display: 'flex', flexDirection: 'column', gap: '32px' }}>
        
        {/* Abas da Dashboard */}
        <div className="glass" style={{ display: 'flex', padding: '6px', borderRadius: '10px', width: 'fit-content', gap: '4px' }}>
          <button 
            onClick={() => setActiveTab('agents')}
            style={{
              background: activeTab === 'agents' ? 'rgba(255,255,255,0.06)' : 'transparent',
              color: activeTab === 'agents' ? '#fff' : 'var(--text-secondary)',
              border: 'none',
              padding: '10px 20px',
              borderRadius: '6px',
              cursor: 'pointer',
              fontWeight: 500,
              fontSize: '0.9rem',
              display: 'flex',
              alignItems: 'center',
              gap: '8px',
              transition: 'all 0.2s'
            }}
          >
            <Terminal size={16} /> Monitor de Agentes
          </button>
          
          <button 
            onClick={() => setActiveTab('niches')}
            style={{
              background: activeTab === 'niches' ? 'rgba(255,255,255,0.06)' : 'transparent',
              color: activeTab === 'niches' ? '#fff' : 'var(--text-secondary)',
              border: 'none',
              padding: '10px 20px',
              borderRadius: '6px',
              cursor: 'pointer',
              fontWeight: 500,
              fontSize: '0.9rem',
              display: 'flex',
              alignItems: 'center',
              gap: '8px',
              transition: 'all 0.2s'
            }}
          >
            <Shield size={16} /> Nichos & Perfis
          </button>

          <button 
            onClick={() => setActiveTab('ugc')}
            style={{
              background: activeTab === 'ugc' ? 'rgba(255,255,255,0.06)' : 'transparent',
              color: activeTab === 'ugc' ? '#fff' : 'var(--text-secondary)',
              border: 'none',
              padding: '10px 20px',
              borderRadius: '6px',
              cursor: 'pointer',
              fontWeight: 500,
              fontSize: '0.9rem',
              display: 'flex',
              alignItems: 'center',
              gap: '8px',
              transition: 'all 0.2s'
            }}
          >
            <Sparkles size={16} /> Estúdio UGC Manual
          </button>
          
          <button 
            onClick={() => setActiveTab('gallery')}
            style={{
              background: activeTab === 'gallery' ? 'rgba(255,255,255,0.06)' : 'transparent',
              color: activeTab === 'gallery' ? '#fff' : 'var(--text-secondary)',
              border: 'none',
              padding: '10px 20px',
              borderRadius: '6px',
              cursor: 'pointer',
              fontWeight: 500,
              fontSize: '0.9rem',
              display: 'flex',
              alignItems: 'center',
              gap: '8px',
              transition: 'all 0.2s'
            }}
          >
            <Video size={16} /> Biblioteca de Vídeos
          </button>
        </div>

        {/* Renderização de Abas */}
        <div style={{ flex: 1 }}>
          {activeTab === 'agents' && (
            <AgentMonitor activeTaskId={activeTaskId} socketMessage={socketMessage} />
          )}
          {activeTab === 'niches' && (
            <NicheManager onTriggerTask={handleTriggerTask} />
          )}
          {activeTab === 'gallery' && (
            <VideoGallery />
          )}
          {activeTab === 'ugc' && (
            <UgcStudio socketMessage={socketMessage} />
          )}
        </div>
      </main>
    </div>
  );
}
