import { createContext } from 'react';
import type { DocumentItem, ChatMessage, ChatSession } from '../types';

export interface UploadResult {
  success: boolean;
  message: string;
  /** Chunks created, on success */
  chunks?: number;
  /** True when the backend refused the upload because the file already exists (HTTP 409) */
  duplicate?: boolean;
}

export interface RagContextType {
  documents: DocumentItem[];
  loadingDocuments: boolean;
  /** Ids of the documents the chat searches in; empty = all documents */
  selectedDocumentIds: number[];
  /** The selected ids resolved to documents (only ones that still exist) */
  selectedDocuments: DocumentItem[];
  toggleSelectDocument: (doc: DocumentItem) => void;
  clearDocumentSelection: () => void;
  fetchDocuments: () => Promise<void>;
  /** Uploads and indexes one file; onProgress reports the share sent (0-1) before server-side indexing */
  uploadDocument: (file: File, onProgress?: (fraction: number) => void) => Promise<UploadResult>;
  deleteDocument: (documentId: number) => Promise<{ success: boolean; message: string }>;
  /** The user's chats, most recently used first */
  sessions: ChatSession[];
  /** The open chat; null = a new chat that is created when its first question is sent */
  activeSessionId: number | null;
  /** Opens a new, empty chat (no server call until a question is sent) */
  startNewChat: () => void;
  renameSession: (sessionId: number, title: string) => Promise<boolean>;
  deleteAllChats: () => Promise<boolean>;
  deleteSession: (sessionId: number) => Promise<boolean>;
  messages: ChatMessage[];
  isQuerying: boolean;
  sendMessage: (question: string) => Promise<void>;
  /** The last question in the chat (null if none); what the regenerate button re-asks */
  lastQuestion: string | null;
  regenerateLastAnswer: () => Promise<void>;
  /** Stops the answer that is being streamed (keeps the text received so far) */
  stopGeneration: () => void;
  backendOnline: boolean;
}

export const RagContext = createContext<RagContextType | undefined>(undefined);
