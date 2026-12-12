import React from 'react';
import { NavLink, Link, useLocation, useNavigate } from 'react-router-dom';
import { BookOpen, LogOut, Plus } from 'lucide-react';
import { useRag } from '../context/useRag';
import { useAuth } from '../context/useAuth';
import { NAV_ITEMS } from './navItems';

// How many chats the sidebar lists; the History page has all of them
const RECENT_CHATS = 6;

export const Sidebar: React.FC = () => {
  const { documents, sessions, activeSessionId, startNewChat } = useRag();
  const { pathname } = useLocation();
  const { logout } = useAuth();
  const navigate = useNavigate();

  const onLogout = () => {
    logout();
    navigate('/login', { replace: true });
  };

  return (
    <aside className="sidebar">
      <div className="sidebar-head">
        <Link to="/chat" className="brand">
          <span className="brand-mark">
            <BookOpen size={18} />
          </span>
          <span className="brand-name">Scrinium</span>
        </Link>
      </div>

      <button type="button" className="btn btn-primary new-chat-btn" onClick={startNewChat}>
        <Plus size={18} />
        <span className="nav-label">Нов чат</span>
      </button>

      <nav className="sidebar-nav">
        {NAV_ITEMS.map(({ to, label, icon: Icon }) => (
          <NavLink
            key={to}
            // the chat entry returns to the chat that was open
            to={to === '/chat' && activeSessionId !== null ? `/chat/${activeSessionId}` : to}
            className={({ isActive }) =>
              `nav-item ${(to === '/chat' ? pathname.startsWith('/chat') : isActive) ? 'active' : ''}`
            }
          >
            <Icon size={19} />
            <span className="nav-label">{label}</span>
            {to === '/documents' && documents.length > 0 && (
              <span className="nav-count">{documents.length}</span>
            )}
          </NavLink>
        ))}
      </nav>

      {sessions.length > 0 && (
        <div className="chat-list">
          <div className="chat-list-title">Скорошни чатове</div>
          {sessions.slice(0, RECENT_CHATS).map((s) => (
            <NavLink
              key={s.id}
              to={`/chat/${s.id}`}
              className={({ isActive }) => `chat-list-item ${isActive ? 'active' : ''}`}
              title={s.title}
            >
              {s.title}
            </NavLink>
          ))}
        </div>
      )}

      <div className="sidebar-foot">
        <button type="button" className="nav-item logout-btn" onClick={onLogout}>
          <LogOut size={19} />
          <span className="nav-label">Изход</span>
        </button>
      </div>
    </aside>
  );
};
