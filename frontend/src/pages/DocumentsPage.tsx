import React, { useState } from 'react';
import { useRag } from '../context/useRag';
import { UploadSection } from '../components/UploadSection';
import { DocumentCard } from '../components/DocumentCard';
import { ConfirmModal } from '../components/ConfirmModal';
import { RefreshCw, FileText, CheckCircle2, Search, X } from 'lucide-react';
import type { DocumentItem } from '../types';
import { useT } from '../i18n';

export const DocumentsPage: React.FC = () => {
  const t = useT();
  const { documents, loadingDocuments, fetchDocuments, deleteDocument } = useRag();

  const [documentToDelete, setDocumentToDelete] = useState<DocumentItem | null>(null);
  const [isDeleting, setIsDeleting] = useState(false);
  const [searchFilter, setSearchFilter] = useState('');
  const [actionNotice, setActionNotice] = useState<string | null>(null);

  const handleConfirmDelete = async () => {
    if (!documentToDelete) return;
    setIsDeleting(true);
    const result = await deleteDocument(documentToDelete.id);
    setIsDeleting(false);
    setDocumentToDelete(null);
    setActionNotice(result.message);
    setTimeout(() => setActionNotice(null), 5000);
  };

  const filteredDocs = documents.filter((doc) =>
    doc.filename.toLowerCase().includes(searchFilter.toLowerCase())
  );

  return (
    <div className="docs-page">
      <section className="card">
        <div className="card-head">
          <div>
            <h2 className="card-title">{t.documents.uploadTitle}</h2>
          </div>
        </div>
        <UploadSection />
      </section>

      {actionNotice && (
        <div className="notice notice-success">
          <CheckCircle2 size={18} />
          <span>{actionNotice}</span>
          <button type="button" className="icon-btn icon-btn-sm" onClick={() => setActionNotice(null)} aria-label={t.common.close}>
            <X size={15} />
          </button>
        </div>
      )}

      <section className="card">
        <div className="card-head">
          <div>
            <h2 className="card-title">{t.documents.mine}</h2>
            <p className="card-desc">{t.documents.ofTotal(filteredDocs.length, documents.length)}</p>
          </div>
          <div className="card-actions">
            <div className="search">
              <Search size={16} />
              <input
                type="text"
                placeholder={t.documents.search}
                value={searchFilter}
                onChange={(e) => setSearchFilter(e.target.value)}
              />
              {searchFilter && (
                <button type="button" className="icon-btn icon-btn-sm" onClick={() => setSearchFilter('')} aria-label={t.documents.clearSearch}>
                  <X size={14} />
                </button>
              )}
            </div>
            <button
              type="button"
              className="btn btn-outline"
              onClick={() => fetchDocuments()}
              disabled={loadingDocuments}
            >
              <RefreshCw size={16} className={loadingDocuments ? 'spin' : ''} />
              <span>{t.common.refresh}</span>
            </button>
          </div>
        </div>

        {loadingDocuments && documents.length === 0 ? (
          <div className="empty">
            <RefreshCw size={28} className="spin" />
            <p>{t.documents.loading}</p>
          </div>
        ) : filteredDocs.length > 0 ? (
          <div className="doc-grid">
            {filteredDocs.map((doc) => (
              <DocumentCard key={doc.id} document={doc} onDeleteRequest={setDocumentToDelete} />
            ))}
          </div>
        ) : (
          <div className="empty">
            <FileText size={36} />
            <h3>{t.documents.noneFound}</h3>
            <p>
              {searchFilter
                ? t.documents.noResults(searchFilter)
                : t.documents.start}
            </p>
          </div>
        )}
      </section>

      <ConfirmModal
        isOpen={Boolean(documentToDelete)}
        title={t.documents.deleteTitle}
        filename={documentToDelete?.filename || ''}
        isDeleting={isDeleting}
        onConfirm={handleConfirmDelete}
        onCancel={() => setDocumentToDelete(null)}
      />
    </div>
  );
};
