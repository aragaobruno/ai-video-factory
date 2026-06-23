import React, { useState, useEffect, useRef } from 'react';
import { Terminal, Shield, MessageSquare, Mic, Film, RefreshCw, Layers } from 'lucide-react';

const AGENT_ICONS = {
  "Roteirista": <MessageSquare size={16} />,
  "Voz": <Mic size={16} />,
  "Legenda": <Terminal size={16} />,
  "Arte": <Film size={16} />,
  "Editor": <Layers size={16} />,
  "Publicador": <Shield size={16} />,
  "Sistema": <RefreshCw size={16} />
};

export default function AgentMonitor({ activeTaskId, socketMessage }) {
  const [tasks, setTasks] = useState([]);
  const [logs, setLogs] = useState([]);
  const [selectedTaskId, setSelectedTaskId] = useState(null);
  const logEndRef = useRef(null);

  // Carregar tarefas ativas/recentes
  const fetchTasks = async () => {
    try {
      const res = await fetch('http://localhost:8000/api/tasks');
      const data = await res.json();
      setTasks(data);
      // Auto selecionar a tarefa ativa se houver
      if (activeTaskId) {
        setSelectedTaskId(activeTaskId);
      } else if (data.length > 0 && !selectedTaskId) {
        setSelectedTaskId(data[0].id);
      }
    } catch (err) {
      console.error("Erro ao buscar tarefas:", err);
    }
  };

  // Carregar logs da tarefa selecionada
  const fetchLogs = async (taskId) => {
    if (!taskId) return;
    try {
      const res = await fetch(`http://localhost:8000/api/tasks/${taskId}/logs`);
      const data = await res.json();
      setLogs(data);
    } catch (err) {
      console.error("Erro ao buscar logs:", err);
    }
  };

  useEffect(() => {
    fetchTasks();
    const interval = setInterval(fetchTasks, 5000);
    return () => clearInterval(interval);
  }, [activeTaskId]);

  useEffect(() => {
    fetchLogs(selectedTaskId);
  }, [selectedTaskId]);

  // Capturar novas mensagens de WebSocket recebidas do pai (App.jsx)
  useEffect(() => {
    if (socketMessage && socketMessage.type === 'log') {
      // Se a mensagem for sobre a tarefa atualmente selecionada, adiciona aos logs
      if (socketMessage.task_id === selectedTaskId) {
        setLogs(prev => [...prev, socketMessage]);
      }
      // Atualizar lista de tarefas para refletir status
      fetchTasks();
    }
  }, [socketMessage, selectedTaskId]);

  // Auto-scroll nos logs
  useEffect(() => {
    logEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [logs]);

  const activeTask = tasks.find(t => t.id === selectedTaskId);

  return (
    <div style={{ display: 'grid', gridTemplateColumns: '300px 1fr', gap: '24px', height: 'calc(100vh - 200px)' }}>
      {/* Coluna Esquerda: Lista de Fila de Geração */}
      <div className="glass" style={{ borderRadius: '12px', padding: '16px', display: 'flex', flexDirection: 'column', gap: '16px', overflowY: 'auto' }}>
        <h3 style={{ fontSize: '1.1rem', fontWeight: 600, borderBottom: '1px solid var(--glass-border)', paddingBottom: '10px' }}>
          Histórico e Fila
        </h3>
        
        <div style={{ display: 'flex', flexDirection: 'column', gap: '10px' }}>
          {tasks.map(t => {
            const isSelected = t.id === selectedTaskId;
            return (
              <div 
                key={t.id}
                onClick={() => setSelectedTaskId(t.id)}
                className="glass"
                style={{ 
                  padding: '12px', 
                  borderRadius: '8px', 
                  cursor: 'pointer',
                  borderColor: isSelected ? 'hsla(var(--primary), 0.5)' : 'var(--glass-border)',
                  background: isSelected ? 'rgba(139, 92, 246, 0.08)' : 'rgba(255,255,255,0.01)',
                  transition: 'all 0.2s'
                }}
              >
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '6px' }}>
                  <span style={{ fontSize: '0.8rem', color: 'var(--text-muted)' }}>#ID {t.id}</span>
                  <span className={`status-${t.status}-text`} style={{ fontSize: '0.75rem', fontWeight: 600, textTransform: 'uppercase', display: 'flex', alignItems: 'center' }}>
                    <span className="dot" style={{ backgroundColor: `var(--status-${t.status})` }}></span>
                    {t.status}
                  </span>
                </div>
                <h4 style={{ fontSize: '0.9rem', fontWeight: 500, whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis', marginBottom: '4px' }}>
                  {t.theme}
                </h4>
                <p style={{ fontSize: '0.75rem', color: 'var(--text-secondary)' }}>
                  Nicho: {t.profile_name}
                </p>
              </div>
            );
          })}
          
          {tasks.length === 0 && (
            <p style={{ color: 'var(--text-muted)', fontSize: '0.85rem', textAlign: 'center', marginTop: '20px' }}>
              Nenhuma tarefa de geração encontrada.
            </p>
          )}
        </div>
      </div>

      {/* Coluna Direita: Monitoramento de Agentes e Terminal */}
      <div style={{ display: 'flex', flexDirection: 'column', gap: '20px', height: '100%' }}>
        {activeTask && (
          <>
            {/* Status Visual dos Agentes para a Tarefa Selecionada */}
            <div className="glass" style={{ borderRadius: '12px', padding: '20px', display: 'grid', gridTemplateColumns: 'repeat(6, 1fr)', gap: '12px' }}>
              {["Roteirista", "Voz", "Legenda", "Arte", "Editor", "Publicador"].map(agent => {
                // Lógica de ativação visual do status baseado no status geral da tarefa
                let isActive = false;
                let isCompleted = false;
                const status = activeTask.status;

                if (agent === "Roteirista") {
                  isActive = status === "writing";
                  isCompleted = ["generating_assets", "compiling", "completed"].includes(status);
                } else if (agent === "Voz") {
                  isActive = status === "generating_assets" && logs.some(l => l.agent_name === "Voz" && !l.message.includes("sucesso"));
                  isCompleted = logs.some(l => l.agent_name === "Voz" && l.message.includes("sucesso"));
                } else if (agent === "Legenda") {
                  isActive = status === "generating_assets" && logs.some(l => l.agent_name === "Legenda" && !l.message.includes("sincronizadas"));
                  isCompleted = logs.some(l => l.agent_name === "Legenda" && l.message.includes("sincronizadas"));
                } else if (agent === "Arte") {
                  isActive = status === "generating_assets" && logs.some(l => l.agent_name === "Arte" && !l.message.includes("sucesso"));
                  isCompleted = logs.some(l => l.agent_name === "Arte" && l.message.includes("sucesso"));
                } else if (agent === "Editor") {
                  isActive = status === "compiling";
                  isCompleted = status === "completed";
                } else if (agent === "Publicador") {
                  isActive = status === "completed" && logs.some(l => l.agent_name === "Publicador" && !l.message.includes("concluída"));
                  isCompleted = logs.some(l => l.agent_name === "Publicador" && l.message.includes("concluída"));
                }

                const cardBg = isCompleted 
                  ? 'rgba(16, 185, 129, 0.08)' 
                  : (isActive ? 'rgba(59, 130, 246, 0.12)' : 'rgba(255,255,255,0.01)');
                const borderVal = isCompleted 
                  ? 'rgba(16, 185, 129, 0.3)' 
                  : (isActive ? 'hsla(var(--secondary), 0.5)' : 'var(--glass-border)');
                const colorVal = isCompleted
                  ? 'var(--status-completed)'
                  : (isActive ? 'hsla(var(--secondary), 1)' : 'var(--text-secondary)');

                return (
                  <div 
                    key={agent} 
                    className="glass" 
                    style={{ 
                      padding: '14px', 
                      borderRadius: '8px', 
                      display: 'flex', 
                      flexDirection: 'column', 
                      alignItems: 'center', 
                      gap: '8px',
                      background: cardBg,
                      borderColor: borderVal,
                      transition: 'all 0.3s',
                      animation: isActive ? 'pulse-glow 1.5s infinite ease-in-out' : 'none'
                    }}
                  >
                    <div style={{ color: colorVal }}>{AGENT_ICONS[agent]}</div>
                    <span style={{ fontSize: '0.8rem', fontWeight: 600, color: '#fff' }}>{agent}</span>
                    <span style={{ fontSize: '0.7rem', color: colorVal, textTransform: 'uppercase', fontWeight: 500 }}>
                      {isCompleted ? "Pronto" : (isActive ? "Trabalhando" : "Aguardando")}
                    </span>
                  </div>
                );
              })}
            </div>

            {/* Terminal Live View */}
            <div className="glass" style={{ borderRadius: '12px', flex: 1, display: 'flex', flexDirection: 'column', overflow: 'hidden' }}>
              {/* Cabeçalho do Terminal */}
              <div style={{ 
                background: 'rgba(255,255,255,0.02)', 
                borderBottom: '1px solid var(--glass-border)', 
                padding: '10px 16px', 
                display: 'flex', 
                alignItems: 'center', 
                justifyContent: 'space-between' 
              }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                  <div style={{ width: '12px', height: '12px', borderRadius: '50%', backgroundColor: '#ef4444' }}></div>
                  <div style={{ width: '12px', height: '12px', borderRadius: '50%', backgroundColor: '#f59e0b' }}></div>
                  <div style={{ width: '12px', height: '12px', borderRadius: '50%', backgroundColor: '#10b981' }}></div>
                  <span style={{ fontSize: '0.8rem', color: 'var(--text-secondary)', marginLeft: '12px', fontWeight: 500 }} className="font-mono">
                    agent_thoughts_stream.sh (Tarefa #{selectedTaskId})
                  </span>
                </div>
                <span style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }} className="font-mono">
                  host: localhost:8000
                </span>
              </div>

              {/* Corpo de Texto Log do Terminal */}
              <div 
                style={{ 
                  flex: 1, 
                  background: '#040406', 
                  padding: '20px', 
                  overflowY: 'auto', 
                  display: 'flex', 
                  flexDirection: 'column', 
                  gap: '8px' 
                }} 
                className="font-mono"
              >
                {logs.map((log, idx) => {
                  const agentColor = {
                    "Roteirista": "#8b5cf6", // Roxo
                    "Voz": "#3b82f6",       // Azul
                    "Legenda": "#10b981",    // Verde
                    "Arte": "#ec4899",      // Rosa
                    "Editor": "#f59e0b",     // Amarelo
                    "Publicador": "#14b8a6", // Ciano
                    "Sistema": "#64748b"    // Slate
                  }[log.agent_name] || "#fff";

                  return (
                    <div key={log.id || idx} style={{ display: 'flex', gap: '8px', lineHeight: '1.4' }}>
                      <span style={{ color: 'var(--text-muted)' }}>[{log.timestamp ? log.timestamp.split(" ")[1] : new Date().toLocaleTimeString()}]</span>
                      <span style={{ color: agentColor, fontWeight: 600 }}>[{log.agent_name}]:</span>
                      <span style={{ color: log.level === 'ERROR' ? '#ef4444' : 'var(--text-primary)' }}>
                        {log.message}
                      </span>
                    </div>
                  );
                })}

                {logs.length === 0 && (
                  <p style={{ color: 'var(--text-muted)' }}>
                    Aguardando logs dos agentes iniciados...
                  </p>
                )}
                <div ref={logEndRef} />
              </div>
            </div>
          </>
        )}

        {!activeTask && (
          <div className="glass" style={{ borderRadius: '12px', padding: '40px', textAlign: 'center', flex: 1, display: 'flex', flexDirection: 'column', justifyContent: 'center', alignItems: 'center', gap: '16px' }}>
            <Terminal size={48} style={{ color: 'var(--text-muted)' }} />
            <h3 style={{ fontSize: '1.2rem', fontWeight: 600 }}>Nenhuma Tarefa Selecionada</h3>
            <p style={{ color: 'var(--text-secondary)', maxWidth: '400px', fontSize: '0.9rem' }}>
              Selecione uma tarefa na fila de geração à esquerda para monitorar os logs dos agentes em tempo real.
            </p>
          </div>
        )}
      </div>
    </div>
  );
}
