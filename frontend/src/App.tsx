import {
  Activity,
  Bot,
  Brain,
  Check,
  ChevronRight,
  Circle,
  FileText,
  FolderPlus,
  Gauge,
  Mic,
  Play,
  Plus,
  RefreshCcw,
  Save,
  Search,
  Send,
  Settings as SettingsIcon,
  SlidersHorizontal,
  Sparkles,
  Upload,
  User,
  Workflow as WorkflowIcon
} from "lucide-react";
import { FormEvent, ReactNode, useEffect, useMemo, useRef, useState } from "react";
import {
  API_URL,
  FileRecord,
  Message,
  Personality,
  Project,
  Settings,
  Task,
  Workflow,
  request
} from "./lib/api";

type Health = { status: string; database: boolean; ollama: boolean; voice: boolean };
type Cognition = { id: string; report: Record<string, any>; created_at: string } | null;
type View = "chat" | "files" | "tasks" | "workflows" | "cognition" | "personalities" | "settings";

const emptySettings: Settings = {
  tts_enabled: false,
  tts_voice: "af_heart",
  stt_enabled: true,
  vad_silence_ms: 800,
  voice_input_mode: "push_to_talk",
  retrieval_top_k: 8,
  similarity_threshold: 45
};

export default function App() {
  const [projects, setProjects] = useState<Project[]>([]);
  const [activeProjectId, setActiveProjectId] = useState<string>("");
  const [personalities, setPersonalities] = useState<Personality[]>([]);
  const [messages, setMessages] = useState<Message[]>([]);
  const [files, setFiles] = useState<FileRecord[]>([]);
  const [tasks, setTasks] = useState<Task[]>([]);
  const [workflows, setWorkflows] = useState<Workflow[]>([]);
  const [settings, setSettings] = useState<Settings>(emptySettings);
  const [cognition, setCognition] = useState<Cognition>(null);
  const [health, setHealth] = useState<Health | null>(null);
  const [view, setView] = useState<View>("chat");
  const [query, setQuery] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const activeProject = useMemo(
    () => projects.find((project) => project.id === activeProjectId) ?? null,
    [projects, activeProjectId]
  );

  async function boot() {
    try {
      const [projectRows, personalityRows, healthRow] = await Promise.all([
        request<Project[]>("/projects"),
        request<Personality[]>("/personalities"),
        request<Health>("/health")
      ]);
      setProjects(projectRows);
      setPersonalities(personalityRows);
      setHealth(healthRow);
      setActiveProjectId((current) => current || projectRows[0]?.id || "");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to reach backend");
    }
  }

  async function loadProject(projectId: string) {
    if (!projectId) return;
    try {
      const [messageRows, fileRows, taskRows, workflowRows, settingsRow, cognitionRow] = await Promise.all([
        request<Message[]>(`/projects/${projectId}/messages`),
        request<FileRecord[]>(`/projects/${projectId}/files`),
        request<Task[]>(`/projects/${projectId}/tasks`),
        request<Workflow[]>(`/projects/${projectId}/workflows`),
        request<Settings>(`/projects/${projectId}/settings`),
        request<Cognition>(`/projects/${projectId}/cognition`)
      ]);
      setMessages(messageRows);
      setFiles(fileRows);
      setTasks(taskRows);
      setWorkflows(workflowRows);
      setSettings(settingsRow);
      setCognition(cognitionRow);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to load project");
    }
  }

  useEffect(() => {
    boot();
  }, []);

  useEffect(() => {
    loadProject(activeProjectId);
  }, [activeProjectId]);

  async function createProject(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const name = String(form.get("name") || "").trim();
    const description = String(form.get("description") || "").trim();
    if (!name) return;
    const project = await request<Project>("/projects", {
      method: "POST",
      body: JSON.stringify({ name, description })
    });
    event.currentTarget.reset();
    setProjects((rows) => [project, ...rows]);
    setActiveProjectId(project.id);
  }

  async function refreshProjectList() {
    setProjects(await request<Project[]>("/projects"));
  }

  return (
    <div className="app-shell">
      <aside className="project-rail">
        <div className="brand-row">
          <Brain size={24} />
          <div>
            <strong>KORTEX</strong>
            <span>Local cognition</span>
          </div>
        </div>

        <form className="new-project" onSubmit={createProject}>
          <input name="name" placeholder="New project" />
          <textarea name="description" placeholder="Description" rows={3} />
          <button type="submit">
            <FolderPlus size={16} />
            Create
          </button>
        </form>

        <div className="rail-title">
          <span>Projects</span>
          <button className="icon-button" onClick={refreshProjectList} title="Refresh projects">
            <RefreshCcw size={16} />
          </button>
        </div>
        <div className="project-list">
          {projects.map((project) => (
            <button
              key={project.id}
              className={`project-item ${project.id === activeProjectId ? "active" : ""}`}
              onClick={() => setActiveProjectId(project.id)}
            >
              <span>
                <strong>{project.name}</strong>
                <small>{project.file_count} files · {project.task_count} tasks · {project.workflow_count} flows</small>
              </span>
              <ChevronRight size={16} />
            </button>
          ))}
        </div>
      </aside>

      <main className="workspace">
        <header className="workspace-header">
          <div>
            <p>{activeProject?.status ?? "ready"}</p>
            <h1>{activeProject?.name ?? "Create a project"}</h1>
          </div>
          <div className="health-row">
            <StatusDot label="DB" ok={health?.database} />
            <StatusDot label="Ollama" ok={health?.ollama} />
            <StatusDot label="Voice" ok={health?.voice} />
          </div>
        </header>

        {error && <div className="notice">{error}</div>}

        {activeProject ? (
          <div className="work-grid">
            <nav className="section-tabs">
              <TabButton view="chat" current={view} setView={setView} icon={<Bot size={17} />} label="Chat" />
              <TabButton view="files" current={view} setView={setView} icon={<FileText size={17} />} label="Files" />
              <TabButton view="tasks" current={view} setView={setView} icon={<Check size={17} />} label="Tasks" />
              <TabButton view="workflows" current={view} setView={setView} icon={<WorkflowIcon size={17} />} label="Flows" />
              <TabButton view="cognition" current={view} setView={setView} icon={<Gauge size={17} />} label="Cognition" />
              <TabButton view="personalities" current={view} setView={setView} icon={<Sparkles size={17} />} label="Persona" />
              <TabButton view="settings" current={view} setView={setView} icon={<SettingsIcon size={17} />} label="Settings" />
            </nav>

            <section className="primary-pane">
              {view === "chat" && (
                <ChatPanel
                  project={activeProject}
                  messages={messages}
                  setMessages={setMessages}
                  settings={settings}
                  busy={busy}
                  setBusy={setBusy}
                />
              )}
              {view === "files" && <FilesPanel project={activeProject} files={files} reload={() => loadProject(activeProject.id)} />}
              {view === "tasks" && <TasksPanel project={activeProject} tasks={tasks} reload={() => loadProject(activeProject.id)} />}
              {view === "workflows" && (
                <WorkflowsPanel project={activeProject} workflows={workflows} reload={() => loadProject(activeProject.id)} />
              )}
              {view === "cognition" && (
                <CognitionPanel
                  project={activeProject}
                  cognition={cognition}
                  setCognition={setCognition}
                  busy={busy}
                  setBusy={setBusy}
                />
              )}
              {view === "personalities" && (
                <PersonalitiesPanel
                  personalities={personalities}
                  project={activeProject}
                  reload={async () => {
                    setPersonalities(await request<Personality[]>("/personalities"));
                    await refreshProjectList();
                  }}
                />
              )}
              {view === "settings" && (
                <SettingsPanel project={activeProject} settings={settings} setSettings={setSettings} />
              )}
            </section>

            <aside className="context-pane">
              <div className="pane-heading">
                <Search size={16} />
                Sources
              </div>
              <SourceList messages={messages} />
              <div className="pane-heading cognition-heading">
                <Activity size={16} />
                Snapshot
              </div>
              <p className="snapshot">{activeProject.description || "No project description yet."}</p>
              {cognition?.report?.completion_percentage !== undefined && (
                <div className="meter">
                  <span style={{ width: `${cognition.report.completion_percentage}%` }} />
                  <strong>{cognition.report.completion_percentage}%</strong>
                </div>
              )}
            </aside>
          </div>
        ) : (
          <div className="empty-state">
            <Plus size={26} />
            <strong>No projects yet</strong>
          </div>
        )}
      </main>
    </div>
  );
}

function StatusDot({ label, ok }: { label: string; ok?: boolean }) {
  return (
    <span className={`status-dot ${ok ? "ok" : ""}`}>
      <Circle size={10} fill="currentColor" />
      {label}
    </span>
  );
}

function TabButton({
  view,
  current,
  setView,
  icon,
  label
}: {
  view: View;
  current: View;
  setView: (view: View) => void;
  icon: ReactNode;
  label: string;
}) {
  return (
    <button className={view === current ? "selected" : ""} onClick={() => setView(view)} title={label}>
      {icon}
      <span>{label}</span>
    </button>
  );
}

function ChatPanel({
  project,
  messages,
  setMessages,
  settings,
  busy,
  setBusy
}: {
  project: Project;
  messages: Message[];
  setMessages: (messages: Message[]) => void;
  settings: Settings;
  busy: boolean;
  setBusy: (busy: boolean) => void;
}) {
  const [content, setContent] = useState("");
  const scrollRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    scrollRef.current?.scrollTo({ top: scrollRef.current.scrollHeight });
  }, [messages]);

  async function send(source: "text" | "voice" = "text") {
    const text = content.trim();
    if (!text || busy) return;
    setContent("");
    setBusy(true);
    try {
      const response = await request<{ message: Message; sources: string[] }>(`/projects/${project.id}/chat`, {
        method: "POST",
        body: JSON.stringify({ content: text, source })
      });
      const latest = await request<Message[]>(`/projects/${project.id}/messages`);
      setMessages(latest.length ? latest : [...messages, response.message]);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="chat-panel">
      <div className="message-list" ref={scrollRef}>
        {messages.map((message) => (
          <article key={message.id} className={`message ${message.role}`}>
            <div className="avatar">{message.role === "user" ? <User size={16} /> : <Bot size={16} />}</div>
            <div>
              <p>{message.content}</p>
              {message.metadata.sources?.length ? <small>{message.metadata.sources.join(", ")}</small> : null}
            </div>
          </article>
        ))}
        {busy && <div className="typing">Thinking...</div>}
      </div>
      <div className="composer">
        <button className="icon-button" title="Voice source" onClick={() => send("voice")} disabled={!settings.stt_enabled || busy}>
          <Mic size={18} />
        </button>
        <textarea value={content} onChange={(event) => setContent(event.target.value)} placeholder="Ask about this project" rows={2} />
        <button onClick={() => send("text")} disabled={busy}>
          <Send size={17} />
          Send
        </button>
      </div>
    </div>
  );
}

function FilesPanel({ project, files, reload }: { project: Project; files: FileRecord[]; reload: () => void }) {
  async function upload(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const input = event.currentTarget.elements.namedItem("file") as HTMLInputElement;
    if (!input.files?.[0]) return;
    const body = new FormData();
    body.append("file", input.files[0]);
    await request<FileRecord>(`/projects/${project.id}/files`, { method: "POST", body });
    event.currentTarget.reset();
    setTimeout(reload, 700);
  }
  return (
    <div className="stack">
      <form className="inline-form" onSubmit={upload}>
        <input name="file" type="file" />
        <button type="submit">
          <Upload size={16} />
          Upload
        </button>
      </form>
      <div className="list-grid">
        {files.map((file) => (
          <article className="row-card" key={file.id}>
            <FileText size={18} />
            <span>
              <strong>{file.filename}</strong>
              <small>{Math.round(file.file_size / 1024)} KB · {file.chunk_count} chunks</small>
            </span>
            <b className={file.indexed ? "badge ok" : "badge"}>{file.indexed ? "indexed" : "pending"}</b>
          </article>
        ))}
      </div>
    </div>
  );
}

function TasksPanel({ project, tasks, reload }: { project: Project; tasks: Task[]; reload: () => void }) {
  async function create(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    await request<Task>(`/projects/${project.id}/tasks`, {
      method: "POST",
      body: JSON.stringify({
        title: form.get("title"),
        description: form.get("description"),
        priority: form.get("priority")
      })
    });
    event.currentTarget.reset();
    reload();
  }
  async function setStatus(task: Task, status: Task["status"]) {
    await request<Task>(`/projects/${project.id}/tasks/${task.id}`, {
      method: "PATCH",
      body: JSON.stringify({ status })
    });
    reload();
  }
  return (
    <div className="stack">
      <form className="inline-form" onSubmit={create}>
        <input name="title" placeholder="Task title" />
        <input name="description" placeholder="Notes" />
        <select name="priority" defaultValue="medium">
          <option>low</option>
          <option>medium</option>
          <option>high</option>
        </select>
        <button type="submit">
          <Plus size={16} />
          Add
        </button>
      </form>
      <div className="list-grid">
        {tasks.map((task) => (
          <article className="row-card" key={task.id}>
            <Check size={18} />
            <span>
              <strong>{task.title}</strong>
              <small>{task.description || "No notes"}</small>
            </span>
            <select value={task.status} onChange={(event) => setStatus(task, event.target.value as Task["status"])}>
              <option value="open">open</option>
              <option value="in_progress">in progress</option>
              <option value="resolved">resolved</option>
              <option value="deferred">deferred</option>
            </select>
            <b className={`badge ${task.priority}`}>{task.priority}</b>
          </article>
        ))}
      </div>
    </div>
  );
}

function WorkflowsPanel({ project, workflows, reload }: { project: Project; workflows: Workflow[]; reload: () => void }) {
  async function generate(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    await request<Workflow>(`/projects/${project.id}/workflows`, {
      method: "POST",
      body: JSON.stringify({ instruction: form.get("instruction") })
    });
    event.currentTarget.reset();
    reload();
  }
  return (
    <div className="stack">
      <form className="inline-form" onSubmit={generate}>
        <input name="instruction" placeholder="lint, test, and build" />
        <button type="submit">
          <Sparkles size={16} />
          Generate
        </button>
      </form>
      {workflows.map((workflow) => (
        <article className="workflow-block" key={workflow.id}>
          <div className="workflow-title">
            <WorkflowIcon size={18} />
            <strong>{workflow.name}</strong>
            <b className="badge">v{workflow.version}</b>
          </div>
          <p>{workflow.description}</p>
          <pre>{JSON.stringify(workflow.commands, null, 2)}</pre>
          <button onClick={() => request(`/projects/${project.id}/workflows/${workflow.id}/run`, {
            method: "POST",
            body: JSON.stringify({ dry_run: true })
          })}>
            <Play size={16} />
            Dry run
          </button>
        </article>
      ))}
    </div>
  );
}

function CognitionPanel({
  project,
  cognition,
  setCognition,
  busy,
  setBusy
}: {
  project: Project;
  cognition: Cognition;
  setCognition: (cognition: Cognition) => void;
  busy: boolean;
  setBusy: (busy: boolean) => void;
}) {
  async function analyze() {
    setBusy(true);
    try {
      setCognition(await request<Cognition>(`/projects/${project.id}/cognition`, { method: "POST" }));
    } finally {
      setBusy(false);
    }
  }
  const report = cognition?.report;
  return (
    <div className="stack">
      <button onClick={analyze} disabled={busy}>
        <Brain size={16} />
        Re-analyze
      </button>
      {report ? (
        <div className="report-grid">
          <Metric label="Completion" value={`${report.completion_percentage ?? 0}%`} />
          <ReportList title="Implemented" items={report.implemented} />
          <ReportList title="Missing" items={report.missing} />
          <ReportList title="Debt" items={(report.technical_debt ?? []).map((item: any) => `${item.severity}: ${item.item}`)} />
          <ReportList title="Next" items={(report.next_steps ?? []).map((item: any) => `${item.priority}: ${item.item}`)} />
        </div>
      ) : (
        <div className="empty-state">No report yet</div>
      )}
    </div>
  );
}

function Metric({ label, value }: { label: string; value: string }) {
  return (
    <div className="metric">
      <span>{label}</span>
      <strong>{value}</strong>
    </div>
  );
}

function ReportList({ title, items = [] }: { title: string; items?: string[] }) {
  return (
    <section className="report-list">
      <h3>{title}</h3>
      {items.map((item, index) => <p key={`${title}-${index}`}>{item}</p>)}
    </section>
  );
}

function PersonalitiesPanel({
  personalities,
  project,
  reload
}: {
  personalities: Personality[];
  project: Project;
  reload: () => Promise<void>;
}) {
  const active = personalities.find((personality) => personality.id === project.personality_id) ?? personalities[0];
  const [draft, setDraft] = useState(active);
  const [preview, setPreview] = useState("");

  useEffect(() => {
    setDraft(active);
  }, [active?.id]);

  if (!draft) return <div className="empty-state">No personas</div>;

  async function save() {
    await request(`/personalities/${draft.id}`, {
      method: "PATCH",
      body: JSON.stringify(draft)
    });
    await request(`/projects/${project.id}`, {
      method: "PATCH",
      body: JSON.stringify({ personality_id: draft.id })
    });
    await reload();
  }

  async function runPreview() {
    const response = await request<{ response: string }>("/personalities/preview", {
      method: "POST",
      body: JSON.stringify({
        system_prompt: draft.system_prompt,
        verbosity: draft.verbosity,
        response_format: draft.response_format,
        tone_tags: draft.tone_tags
      })
    });
    setPreview(response.response);
  }

  return (
    <div className="persona-grid">
      <div className="list-grid">
        {personalities.map((personality) => (
          <button className={`persona-choice ${draft.id === personality.id ? "active" : ""}`} key={personality.id} onClick={() => setDraft(personality)}>
            <Sparkles size={16} />
            {personality.name}
          </button>
        ))}
      </div>
      <div className="editor">
        <input value={draft.name} onChange={(event) => setDraft({ ...draft, name: event.target.value })} />
        <textarea value={draft.system_prompt} rows={8} onChange={(event) => setDraft({ ...draft, system_prompt: event.target.value })} />
        <div className="inline-form">
          <select value={draft.verbosity} onChange={(event) => setDraft({ ...draft, verbosity: event.target.value as Personality["verbosity"] })}>
            <option value="terse">terse</option>
            <option value="medium">medium</option>
            <option value="verbose">verbose</option>
          </select>
          <select value={draft.response_format} onChange={(event) => setDraft({ ...draft, response_format: event.target.value as Personality["response_format"] })}>
            <option value="prose">prose</option>
            <option value="markdown">markdown</option>
            <option value="bullet_points">bullet points</option>
          </select>
          <button onClick={save}>
            <Save size={16} />
            Save
          </button>
          <button onClick={runPreview}>
            <Sparkles size={16} />
            Preview
          </button>
        </div>
        {preview && <pre className="preview">{preview}</pre>}
      </div>
    </div>
  );
}

function SettingsPanel({
  project,
  settings,
  setSettings
}: {
  project: Project;
  settings: Settings;
  setSettings: (settings: Settings) => void;
}) {
  async function patch(next: Partial<Settings>) {
    const updated = await request<Settings>(`/projects/${project.id}/settings`, {
      method: "PATCH",
      body: JSON.stringify(next)
    });
    setSettings(updated);
  }
  return (
    <div className="settings-grid">
      <label>
        <span>TTS</span>
        <input type="checkbox" checked={settings.tts_enabled} onChange={(event) => patch({ tts_enabled: event.target.checked })} />
      </label>
      <label>
        <span>STT</span>
        <input type="checkbox" checked={settings.stt_enabled} onChange={(event) => patch({ stt_enabled: event.target.checked })} />
      </label>
      <label>
        <span>Top K</span>
        <input type="range" min="1" max="20" value={settings.retrieval_top_k} onChange={(event) => patch({ retrieval_top_k: Number(event.target.value) })} />
      </label>
      <label>
        <span>Threshold</span>
        <input type="range" min="0" max="100" value={settings.similarity_threshold} onChange={(event) => patch({ similarity_threshold: Number(event.target.value) })} />
      </label>
      <label>
        <span>Voice</span>
        <select value={settings.tts_voice} onChange={(event) => patch({ tts_voice: event.target.value })}>
          <option value="af_heart">af_heart</option>
          <option value="af_bella">af_bella</option>
          <option value="am_adam">am_adam</option>
          <option value="bf_emma">bf_emma</option>
        </select>
      </label>
      <label>
        <span>Input</span>
        <select value={settings.voice_input_mode} onChange={(event) => patch({ voice_input_mode: event.target.value as Settings["voice_input_mode"] })}>
          <option value="push_to_talk">push to talk</option>
          <option value="continuous">continuous</option>
        </select>
      </label>
      <div className="api-line">
        <SlidersHorizontal size={17} />
        {API_URL}
      </div>
    </div>
  );
}

function SourceList({ messages }: { messages: Message[] }) {
  const sources = [...messages].reverse().find((message) => message.metadata.sources?.length)?.metadata.sources ?? [];
  if (!sources.length) return <p className="muted">No cited chunks yet.</p>;
  return (
    <div className="source-list">
      {sources.map((source) => (
        <span key={source}>{source}</span>
      ))}
    </div>
  );
}
