import React from 'react';

interface ViewToggleProps {
  currentView: 'edit' | 'preview';
  onViewChange: (view: 'edit' | 'preview') => void;
  hasPreview: boolean;
  isGenerating: boolean;
  onGeneratePreview: () => void;
  disabled?: boolean;
}

export const ViewToggle: React.FC<ViewToggleProps> = ({
  currentView,
  onViewChange,
  hasPreview,
  isGenerating,
  onGeneratePreview,
  disabled = false,
}) => {
  return (
    <div className="view-toggle">
      <button
        className={currentView === 'edit' ? 'active' : ''}
        onClick={() => onViewChange('edit')}
        disabled={disabled}
        title="Edit View - Select text and use AI features"
      >
        <span className="btn-icon">✏️</span>
        Edit View
      </button>

      {isGenerating ? (
        <button disabled className="generating">
          <span className="spinner"></span>
          Generating...
        </button>
      ) : !hasPreview ? (
        <button
          onClick={onGeneratePreview}
          className="generate-btn"
          disabled={disabled}
          title="Generate PDF preview for exact rendering"
        >
          <span className="btn-icon">👁️</span>
          Generate Preview
        </button>
      ) : (
        <button
          className={currentView === 'preview' ? 'active' : ''}
          onClick={() => onViewChange('preview')}
          disabled={disabled}
          title="Preview - See exact document formatting"
        >
          <span className="btn-icon">📄</span>
          Preview
        </button>
      )}
    </div>
  );
};
