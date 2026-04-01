/**
 * KORTEX File Browser Component
 * Browse and search indexed files across all drives
 */

import { useState, useEffect, useCallback } from 'react';
import './FileBrowser.css';

// Types
interface IndexedFile {
  id: string;
  filepath: string;
  filename: string;
  extension: string;
  drive: string;
  parent_dir: string;
  size_bytes: number;
  file_created: string | null;
  file_modified: string | null;
  mime_type: string | null;
  file_category: string;
  content_hash: string | null;
  exists: boolean;
}

interface FileStats {
  total_files: number;
  by_category: Record<string, number>;
  by_drive: Record<string, { count: number; size_bytes: number }>;
  top_extensions: Record<string, number>;
}

interface ScanJob {
  job_id: string;
  status: string;
  target_path: string;
}

const API_BASE = 'http://localhost:8420';

// Category icons
const CATEGORY_ICONS: Record<string, string> = {
  code: '💻',
  document: '📄',
  image: '🖼️',
  video: '🎬',
  audio: '🎵',
  archive: '📦',
  data: '📊',
  config: '⚙️',
  other: '📁',
};

// Format file size
function formatSize(bytes: number): string {
  if (bytes === 0) return '0 B';
  const k = 1024;
  const sizes = ['B', 'KB', 'MB', 'GB', 'TB'];
  const i = Math.floor(Math.log(bytes) / Math.log(k));
  return parseFloat((bytes / Math.pow(k, i)).toFixed(1)) + ' ' + sizes[i];
}

// Format date
function formatDate(dateStr: string | null): string {
  if (!dateStr) return '—';
  const date = new Date(dateStr);
  return date.toLocaleDateString() + ' ' + date.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
}

export default function FileBrowser() {
  // State
  const [files, setFiles] = useState<IndexedFile[]>([]);
  const [stats, setStats] = useState<FileStats | null>(null);
  const [drives, setDrives] = useState<string[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [isScanning, setIsScanning] = useState(false);
  const [scanJobs, setScanJobs] = useState<ScanJob[]>([]);
  
  // Search filters
  const [query, setQuery] = useState('');
  const [selectedDrive, setSelectedDrive] = useState<string>('');
  const [selectedCategory, setSelectedCategory] = useState<string>('');
  const [selectedExtension, setSelectedExtension] = useState<string>('');
  const [daysAgo, setDaysAgo] = useState<number>(0);
  
  // View mode
  const [viewMode, setViewMode] = useState<'list' | 'grid'>('list');
  const [activeTab, setActiveTab] = useState<'browse' | 'stats' | 'scan'>('browse');

  // Fetch initial data
  useEffect(() => {
    const fetchData = async () => {
      try {
        const [statsRes, drivesRes] = await Promise.all([
          fetch(`${API_BASE}/api/files/stats`),
          fetch(`${API_BASE}/api/files/drives`),
        ]);

        if (statsRes.ok) {
          setStats(await statsRes.json());
        }
        if (drivesRes.ok) {
          const data = await drivesRes.json();
          setDrives(data.drives || []);
        }
      } catch (error) {
        console.error('Failed to fetch file data:', error);
      } finally {
        setIsLoading(false);
      }
    };

    fetchData();
  }, []);

  // Search files
  const searchFiles = useCallback(async () => {
    setIsLoading(true);
    try {
      const params = new URLSearchParams();
      if (query) params.append('query', query);
      if (selectedDrive) params.append('drive', selectedDrive);
      if (selectedCategory) params.append('category', selectedCategory);
      if (selectedExtension) params.append('extension', selectedExtension);
      if (daysAgo > 0) params.append('days_ago', daysAgo.toString());
      params.append('limit', '100');

      const res = await fetch(`${API_BASE}/api/files/search?${params}`);
      if (res.ok) {
        setFiles(await res.json());
      }
    } catch (error) {
      console.error('Search failed:', error);
    } finally {
      setIsLoading(false);
    }
  }, [query, selectedDrive, selectedCategory, selectedExtension, daysAgo]);

  // Trigger search when filters change
  useEffect(() => {
    const timer = setTimeout(() => {
      searchFiles();
    }, 300);
    return () => clearTimeout(timer);
  }, [searchFiles]);

  // Start scan
  const startScan = useCallback(async (path?: string) => {
    setIsScanning(true);
    try {
      const endpoint = path 
        ? `${API_BASE}/api/files/scan`
        : `${API_BASE}/api/files/scan/all`;
      
      const res = await fetch(endpoint, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: path ? JSON.stringify({ path }) : undefined,
      });

      if (res.ok) {
        const data = await res.json();
        if (Array.isArray(data)) {
          setScanJobs(data);
        } else {
          setScanJobs([data]);
        }
      }
    } catch (error) {
      console.error('Scan failed:', error);
    } finally {
      setIsScanning(false);
    }
  }, []);

  // Load recent files
  const loadRecent = useCallback(async () => {
    setIsLoading(true);
    try {
      const res = await fetch(`${API_BASE}/api/files/recent?days=7&limit=100`);
      if (res.ok) {
        setFiles(await res.json());
      }
    } catch (error) {
      console.error('Failed to load recent files:', error);
    } finally {
      setIsLoading(false);
    }
  }, []);

  // Load large files
  const loadLargeFiles = useCallback(async () => {
    setIsLoading(true);
    try {
      const res = await fetch(`${API_BASE}/api/files/large?min_size_mb=50&limit=100`);
      if (res.ok) {
        setFiles(await res.json());
      }
    } catch (error) {
      console.error('Failed to load large files:', error);
    } finally {
      setIsLoading(false);
    }
  }, []);

  if (isLoading && !files.length && !stats) {
    return (
      <div className="file-browser">
        <div className="loading">Loading file index...</div>
      </div>
    );
  }

  return (
    <div className="file-browser">
      <header className="browser-header">
        <h1>📂 File Browser</h1>
        <p>Search and explore your indexed files</p>
      </header>

      {/* Tab navigation */}
      <nav className="tab-nav">
        <button
          className={activeTab === 'browse' ? 'active' : ''}
          onClick={() => setActiveTab('browse')}
        >
          🔍 Browse
        </button>
        <button
          className={activeTab === 'stats' ? 'active' : ''}
          onClick={() => setActiveTab('stats')}
        >
          📊 Statistics
        </button>
        <button
          className={activeTab === 'scan' ? 'active' : ''}
          onClick={() => setActiveTab('scan')}
        >
          🔄 Scan
        </button>
      </nav>

      {/* Browse Tab */}
      {activeTab === 'browse' && (
        <section className="browse-section">
          {/* Search Bar */}
          <div className="search-bar">
            <input
              type="text"
              placeholder="Search files by name..."
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              className="search-input"
            />
            
            <select
              value={selectedDrive}
              onChange={(e) => setSelectedDrive(e.target.value)}
              className="filter-select"
            >
              <option value="">All Drives</option>
              {drives.map(drive => (
                <option key={drive} value={drive}>{drive}</option>
              ))}
            </select>

            <select
              value={selectedCategory}
              onChange={(e) => setSelectedCategory(e.target.value)}
              className="filter-select"
            >
              <option value="">All Categories</option>
              {Object.keys(CATEGORY_ICONS).map(cat => (
                <option key={cat} value={cat}>{CATEGORY_ICONS[cat]} {cat}</option>
              ))}
            </select>

            <select
              value={daysAgo}
              onChange={(e) => setDaysAgo(parseInt(e.target.value))}
              className="filter-select"
            >
              <option value="0">Any time</option>
              <option value="1">Today</option>
              <option value="7">This week</option>
              <option value="30">This month</option>
              <option value="365">This year</option>
            </select>
          </div>

          {/* Quick Actions */}
          <div className="quick-actions">
            <button onClick={loadRecent}>📅 Recent Files</button>
            <button onClick={loadLargeFiles}>📦 Large Files (&gt;50MB)</button>
            <button onClick={() => searchFiles()}>🔄 Refresh</button>
          </div>

          {/* File List */}
          <div className={`file-list ${viewMode}`}>
            {isLoading ? (
              <div className="loading">Searching...</div>
            ) : files.length === 0 ? (
              <div className="empty-state">
                <p>No files found</p>
                <p className="hint">Try adjusting your search filters or scan your drives</p>
              </div>
            ) : (
              files.map(file => (
                <div key={file.id} className="file-item">
                  <span className="file-icon">
                    {CATEGORY_ICONS[file.file_category] || '📁'}
                  </span>
                  <div className="file-info">
                    <span className="file-name" title={file.filepath}>
                      {file.filename}
                    </span>
                    <span className="file-path">{file.parent_dir}</span>
                  </div>
                  <span className="file-ext">{file.extension}</span>
                  <span className="file-size">{formatSize(file.size_bytes)}</span>
                  <span className="file-date">{formatDate(file.file_modified)}</span>
                  <span className="file-drive">{file.drive}</span>
                </div>
              ))
            )}
          </div>

          <div className="results-info">
            Showing {files.length} files
            {stats?.total_files && ` of ${stats.total_files.toLocaleString()} indexed`}
          </div>
        </section>
      )}

      {/* Stats Tab */}
      {activeTab === 'stats' && stats && (
        <section className="stats-section">
          <div className="stats-grid">
            {/* Total Files */}
            <div className="stat-card total">
              <h3>Total Files</h3>
              <span className="stat-value">{stats.total_files?.toLocaleString() || 0}</span>
            </div>

            {/* By Category */}
            <div className="stat-card categories">
              <h3>By Category</h3>
              <div className="category-list">
                {Object.entries(stats.by_category || {}).map(([cat, count]) => (
                  <div key={cat} className="category-item">
                    <span>{CATEGORY_ICONS[cat] || '📁'} {cat}</span>
                    <span>{count.toLocaleString()}</span>
                  </div>
                ))}
              </div>
            </div>

            {/* By Drive */}
            <div className="stat-card drives">
              <h3>By Drive</h3>
              <div className="drive-list">
                {Object.entries(stats.by_drive || {}).map(([drive, data]) => (
                  <div key={drive} className="drive-item">
                    <span className="drive-name">💾 {drive}</span>
                    <span>{data.count.toLocaleString()} files</span>
                    <span>{formatSize(data.size_bytes)}</span>
                  </div>
                ))}
              </div>
            </div>

            {/* Top Extensions */}
            <div className="stat-card extensions">
              <h3>Top Extensions</h3>
              <div className="extension-list">
                {Object.entries(stats.top_extensions || {}).slice(0, 10).map(([ext, count]) => (
                  <div key={ext} className="extension-item">
                    <span>{ext || '(none)'}</span>
                    <span>{count.toLocaleString()}</span>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </section>
      )}

      {/* Scan Tab */}
      {activeTab === 'scan' && (
        <section className="scan-section">
          <h2>Index Your Files</h2>
          <p>Scan your drives to build the file index for instant search and AI knowledge.</p>

          <div className="scan-actions">
            <button
              className="scan-btn primary"
              onClick={() => startScan()}
              disabled={isScanning}
            >
              {isScanning ? '⏳ Scanning...' : '🔄 Scan All Drives'}
            </button>
          </div>

          <div className="drive-list-scan">
            <h3>Available Drives</h3>
            {drives.map(drive => (
              <div key={drive} className="drive-scan-item">
                <span>💾 {drive}</span>
                <button
                  onClick={() => startScan(drive)}
                  disabled={isScanning}
                >
                  Scan
                </button>
              </div>
            ))}
          </div>

          {/* Scan Jobs */}
          {scanJobs.length > 0 && (
            <div className="scan-jobs">
              <h3>Scan Progress</h3>
              {scanJobs.map(job => (
                <div key={job.job_id} className="scan-job">
                  <span className="job-path">{job.target_path}</span>
                  <span className={`job-status ${job.status}`}>{job.status}</span>
                </div>
              ))}
            </div>
          )}
        </section>
      )}
    </div>
  );
}
