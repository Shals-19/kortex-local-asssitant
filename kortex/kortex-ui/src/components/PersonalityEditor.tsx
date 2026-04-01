/**
 * KORTEX Personality Editor Component
 * Manage AI personality presets and customization
 */

import { useState, useEffect, useCallback } from 'react';
import './PersonalityEditor.css';

// Types
interface PersonalityPreset {
  name: string;
  description: string;
  tone: string;
  speech_patterns: string[];
  formality_level: number;
  humor_level: number;
  verbosity: number;
  traits: string[];
  example_responses: {
    greeting: string;
    task_complete: string;
    error: string;
  };
}

interface BrainContent {
  raw_content: string;
  custom_personality: string | null;
  user_name: string | null;
  preferences: Record<string, string>;
}

interface UserPreferences {
  name: string;
  nickname: string;
  timezone: string;
  working_hours: string;
  communication_style: string;
  technical_level: string;
  primary_language: string;
}

const API_BASE = 'http://localhost:8420';

export default function PersonalityEditor() {
  // State
  const [presets, setPresets] = useState<Record<string, PersonalityPreset>>({});
  const [activePreset, setActivePreset] = useState<string>('neutral');
  const [brainContent, setBrainContent] = useState<BrainContent | null>(null);
  const [preferences, setPreferences] = useState<UserPreferences>({
    name: '',
    nickname: '',
    timezone: '',
    working_hours: '',
    communication_style: 'balanced',
    technical_level: 'intermediate',
    primary_language: 'English',
  });
  const [customInstructions, setCustomInstructions] = useState('');
  const [isLoading, setIsLoading] = useState(true);
  const [isSaving, setIsSaving] = useState(false);
  const [activeTab, setActiveTab] = useState<'presets' | 'customize' | 'brain'>('presets');
  const [saveMessage, setSaveMessage] = useState<{ type: 'success' | 'error'; text: string } | null>(null);

  // Fetch presets and brain content
  useEffect(() => {
    const fetchData = async () => {
      try {
        const [presetsRes, brainRes] = await Promise.all([
          fetch(`${API_BASE}/api/personality/presets`),
          fetch(`${API_BASE}/api/personality/brain`),
        ]);

        if (presetsRes.ok) {
          const presetsData = await presetsRes.json();
          setPresets(presetsData);
        }

        if (brainRes.ok) {
          const brainData: BrainContent = await brainRes.json();
          setBrainContent(brainData);
          
          // Extract preferences
          if (brainData.preferences) {
            setPreferences(prev => ({
              ...prev,
              ...brainData.preferences,
              name: brainData.user_name || prev.name,
            }));
          }
          
          // Try to detect active preset
          if (brainData.custom_personality) {
            const content = brainData.custom_personality.toLowerCase();
            for (const key of Object.keys(presetsData || {})) {
              if (content.includes(key) || content.includes(presetsData[key]?.name?.toLowerCase() || '')) {
                setActivePreset(key);
                break;
              }
            }
          }
        }
      } catch (error) {
        console.error('Failed to fetch personality data:', error);
      } finally {
        setIsLoading(false);
      }
    };

    fetchData();
  }, []);

  // Apply preset
  const applyPreset = useCallback(async (presetId: string) => {
    setIsSaving(true);
    setSaveMessage(null);
    
    try {
      const res = await fetch(`${API_BASE}/api/personality/brain/apply-preset/${presetId}`, {
        method: 'POST',
      });

      if (res.ok) {
        const data = await res.json();
        setActivePreset(presetId);
        setSaveMessage({ type: 'success', text: `${data.name} personality activated!` });
        
        // Refresh brain content
        const brainRes = await fetch(`${API_BASE}/api/personality/brain`);
        if (brainRes.ok) {
          setBrainContent(await brainRes.json());
        }
      } else {
        setSaveMessage({ type: 'error', text: 'Failed to apply preset' });
      }
    } catch (error) {
      setSaveMessage({ type: 'error', text: 'Connection error' });
    } finally {
      setIsSaving(false);
    }
  }, []);

  // Save preferences
  const savePreferences = useCallback(async () => {
    setIsSaving(true);
    setSaveMessage(null);

    try {
      const res = await fetch(`${API_BASE}/api/personality/brain/preferences`, {
        method: 'PATCH',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(preferences),
      });

      if (res.ok) {
        setSaveMessage({ type: 'success', text: 'Preferences saved!' });
      } else {
        setSaveMessage({ type: 'error', text: 'Failed to save preferences' });
      }
    } catch (error) {
      setSaveMessage({ type: 'error', text: 'Connection error' });
    } finally {
      setIsSaving(false);
    }
  }, [preferences]);

  // Save full brain content
  const saveBrainContent = useCallback(async () => {
    if (!brainContent) return;
    
    setIsSaving(true);
    setSaveMessage(null);

    try {
      const res = await fetch(`${API_BASE}/api/personality/brain`, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ content: brainContent.raw_content }),
      });

      if (res.ok) {
        setSaveMessage({ type: 'success', text: 'Brain file saved!' });
      } else {
        setSaveMessage({ type: 'error', text: 'Failed to save brain file' });
      }
    } catch (error) {
      setSaveMessage({ type: 'error', text: 'Connection error' });
    } finally {
      setIsSaving(false);
    }
  }, [brainContent]);

  // Reset brain to template
  const resetBrain = useCallback(async () => {
    if (!confirm('This will reset your brain.md to the default template. Are you sure?')) {
      return;
    }

    setIsSaving(true);
    try {
      const res = await fetch(`${API_BASE}/api/personality/brain/reset`, {
        method: 'POST',
      });

      if (res.ok) {
        setSaveMessage({ type: 'success', text: 'Brain file reset to default!' });
        // Refresh brain content
        const brainRes = await fetch(`${API_BASE}/api/personality/brain`);
        if (brainRes.ok) {
          setBrainContent(await brainRes.json());
        }
      }
    } catch (error) {
      setSaveMessage({ type: 'error', text: 'Connection error' });
    } finally {
      setIsSaving(false);
    }
  }, []);

  if (isLoading) {
    return (
      <div className="personality-editor">
        <div className="loading">Loading personality settings...</div>
      </div>
    );
  }

  return (
    <div className="personality-editor">
      <header className="editor-header">
        <h1>🧠 Personality Editor</h1>
        <p>Customize how KORTEX communicates with you</p>
      </header>

      {/* Save message */}
      {saveMessage && (
        <div className={`save-message ${saveMessage.type}`}>
          {saveMessage.text}
        </div>
      )}

      {/* Tab navigation */}
      <nav className="tab-nav">
        <button
          className={activeTab === 'presets' ? 'active' : ''}
          onClick={() => setActiveTab('presets')}
        >
          🎭 Presets
        </button>
        <button
          className={activeTab === 'customize' ? 'active' : ''}
          onClick={() => setActiveTab('customize')}
        >
          ⚙️ Customize
        </button>
        <button
          className={activeTab === 'brain' ? 'active' : ''}
          onClick={() => setActiveTab('brain')}
        >
          📝 Brain File
        </button>
      </nav>

      {/* Presets Tab */}
      {activeTab === 'presets' && (
        <section className="presets-section">
          <h2>Choose Your AI Personality</h2>
          <div className="presets-grid">
            {Object.entries(presets).map(([id, preset]) => (
              <div
                key={id}
                className={`preset-card ${activePreset === id ? 'active' : ''}`}
                onClick={() => applyPreset(id)}
              >
                <div className="preset-header">
                  <h3>{preset.name}</h3>
                  {activePreset === id && <span className="active-badge">Active</span>}
                </div>
                <p className="preset-description">{preset.description}</p>
                
                <div className="preset-stats">
                  <div className="stat">
                    <label>Formality</label>
                    <div className="stat-bar">
                      <div
                        className="stat-fill"
                        style={{ width: `${preset.formality_level * 10}%` }}
                      />
                    </div>
                    <span>{preset.formality_level}/10</span>
                  </div>
                  <div className="stat">
                    <label>Humor</label>
                    <div className="stat-bar">
                      <div
                        className="stat-fill humor"
                        style={{ width: `${preset.humor_level * 10}%` }}
                      />
                    </div>
                    <span>{preset.humor_level}/10</span>
                  </div>
                  <div className="stat">
                    <label>Verbosity</label>
                    <div className="stat-bar">
                      <div
                        className="stat-fill verbosity"
                        style={{ width: `${preset.verbosity * 10}%` }}
                      />
                    </div>
                    <span>{preset.verbosity}/10</span>
                  </div>
                </div>

                <div className="preset-traits">
                  {preset.traits.slice(0, 3).map((trait, i) => (
                    <span key={i} className="trait-tag">{trait}</span>
                  ))}
                </div>

                <div className="preset-example">
                  <strong>Example:</strong>
                  <p>"{preset.example_responses.greeting}"</p>
                </div>
              </div>
            ))}
          </div>
        </section>
      )}

      {/* Customize Tab */}
      {activeTab === 'customize' && (
        <section className="customize-section">
          <h2>Your Preferences</h2>
          
          <div className="preferences-form">
            <div className="form-group">
              <label htmlFor="name">Your Name</label>
              <input
                id="name"
                type="text"
                value={preferences.name}
                onChange={(e) => setPreferences({ ...preferences, name: e.target.value })}
                placeholder="What should KORTEX call you?"
              />
            </div>

            <div className="form-group">
              <label htmlFor="nickname">Nickname (optional)</label>
              <input
                id="nickname"
                type="text"
                value={preferences.nickname}
                onChange={(e) => setPreferences({ ...preferences, nickname: e.target.value })}
                placeholder="e.g., Boss, Chief, Captain"
              />
            </div>

            <div className="form-group">
              <label htmlFor="timezone">Timezone</label>
              <input
                id="timezone"
                type="text"
                value={preferences.timezone}
                onChange={(e) => setPreferences({ ...preferences, timezone: e.target.value })}
                placeholder="e.g., America/New_York, UTC+5:30"
              />
            </div>

            <div className="form-group">
              <label htmlFor="working_hours">Working Hours</label>
              <input
                id="working_hours"
                type="text"
                value={preferences.working_hours}
                onChange={(e) => setPreferences({ ...preferences, working_hours: e.target.value })}
                placeholder="e.g., 9:00 AM - 6:00 PM"
              />
            </div>

            <div className="form-group">
              <label htmlFor="communication_style">Communication Style</label>
              <select
                id="communication_style"
                value={preferences.communication_style}
                onChange={(e) => setPreferences({ ...preferences, communication_style: e.target.value })}
              >
                <option value="formal">Formal</option>
                <option value="balanced">Balanced</option>
                <option value="casual">Casual</option>
                <option value="technical">Technical</option>
              </select>
            </div>

            <div className="form-group">
              <label htmlFor="technical_level">Technical Level</label>
              <select
                id="technical_level"
                value={preferences.technical_level}
                onChange={(e) => setPreferences({ ...preferences, technical_level: e.target.value })}
              >
                <option value="beginner">Beginner - Explain everything</option>
                <option value="intermediate">Intermediate - Some explanation</option>
                <option value="expert">Expert - Minimal explanation</option>
              </select>
            </div>

            <div className="form-group">
              <label htmlFor="primary_language">Primary Language</label>
              <input
                id="primary_language"
                type="text"
                value={preferences.primary_language}
                onChange={(e) => setPreferences({ ...preferences, primary_language: e.target.value })}
                placeholder="e.g., English, Spanish"
              />
            </div>

            <div className="form-actions">
              <button
                className="save-btn"
                onClick={savePreferences}
                disabled={isSaving}
              >
                {isSaving ? 'Saving...' : 'Save Preferences'}
              </button>
            </div>
          </div>
        </section>
      )}

      {/* Brain File Tab */}
      {activeTab === 'brain' && (
        <section className="brain-section">
          <h2>Edit Brain File</h2>
          <p className="brain-help">
            This is your KORTEX super-prompt. Edit directly to fine-tune personality and behavior.
          </p>

          <textarea
            className="brain-editor"
            value={brainContent?.raw_content || ''}
            onChange={(e) => setBrainContent(prev => prev ? { ...prev, raw_content: e.target.value } : null)}
            spellCheck={false}
          />

          <div className="form-actions">
            <button
              className="reset-btn"
              onClick={resetBrain}
              disabled={isSaving}
            >
              Reset to Default
            </button>
            <button
              className="save-btn"
              onClick={saveBrainContent}
              disabled={isSaving}
            >
              {isSaving ? 'Saving...' : 'Save Brain File'}
            </button>
          </div>
        </section>
      )}
    </div>
  );
}
