import React from 'react';

interface PDFPreviewProps {
  docId: string;
  onClose: () => void;
  onRefresh: () => void;
}

export const PDFPreview: React.FC<PDFPreviewProps> = ({ 
  docId, 
  onClose,
  onRefresh 
}) => {
  const pdfUrl = `http://localhost:8000/preview/${docId}`;
  
  return (
    <div className="pdf-preview-container">
      <div className="pdf-preview-header">
        <div className="pdf-preview-title">
          <span className="preview-icon">📄</span>
          <span>Preview (Exact Rendering)</span>
        </div>
        <div className="pdf-actions">
          <button 
            onClick={onRefresh}
            className="refresh-btn"
            title="Regenerate preview after changes"
          >
            <span>🔄</span> Refresh
          </button>
          <button 
            onClick={() => window.open(pdfUrl, '_blank')}
            className="open-btn"
            title="Open in new tab"
          >
            <span>↗️</span> Open
          </button>
          <button 
            onClick={onClose}
            className="back-btn"
          >
            <span>✏️</span> Back to Edit
          </button>
        </div>
      </div>
      <div className="pdf-preview-info">
        <span className="info-badge">LibreOffice Rendering</span>
        <span className="info-text">
          This preview shows the exact formatting as it will appear when exported. 
          Use Edit View to select text for AI features.
        </span>
      </div>
      <iframe 
        src={pdfUrl}
        className="pdf-frame"
        title="Document Preview"
      />
    </div>
  );
};
