import React, { Component } from 'react'
import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import './index.css'
import App from './App.jsx'

class ErrorBoundary extends Component {
  constructor(props) {
    super(props);
    this.state = { hasError: false, error: null };
  }

  static getDerivedStateFromError(error) {
    return { hasError: true, error };
  }

  componentDidCatch(error, errorInfo) {
    console.error("ErrorBoundary caught an error:", error, errorInfo);
  }

  render() {
    if (this.state.hasError) {
      return (
        <div style={{ 
          padding: '40px', 
          color: '#f43f5e', 
          backgroundColor: '#09090b', 
          minHeight: '100vh', 
          display: 'flex', 
          flexDirection: 'column', 
          justifyContent: 'center', 
          alignItems: 'center', 
          gap: '20px',
          fontFamily: 'sans-serif'
        }}>
          <h2 style={{ fontSize: '1.5rem', fontWeight: 600 }}>Ocorreu um erro na renderização do painel</h2>
          <p style={{ color: '#a1a1aa', maxWidth: '600px', textAlign: 'center', lineHeight: '1.5', fontSize: '0.9rem' }}>
            {this.state.error?.toString()}
          </p>
          <p style={{ color: '#71717a', fontSize: '0.8rem' }}>
            Nota: Se você estiver usando extensão de tradução (como o Google Tradutor), desative-a para este site, pois ela pode quebrar a sincronização do React.
          </p>
          <button 
            onClick={() => window.location.reload()} 
            style={{ 
              padding: '12px 24px', 
              background: '#2563eb', 
              border: 'none', 
              color: '#fff', 
              borderRadius: '8px', 
              cursor: 'pointer',
              fontWeight: 600,
              fontSize: '0.9rem',
              boxShadow: '0 4px 12px rgba(37, 99, 235, 0.2)'
            }}
          >
            Recarregar Painel
          </button>
        </div>
      );
    }

    return this.props.children;
  }
}

createRoot(document.getElementById('root')).render(
  <StrictMode>
    <ErrorBoundary>
      <App />
    </ErrorBoundary>
  </StrictMode>,
)
