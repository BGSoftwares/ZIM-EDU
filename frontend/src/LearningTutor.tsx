import { FormEvent, useCallback, useEffect, useState } from "react";
import { apiFetch, readApiError } from "./api";

type Mode = "tutor" | "practice";
type Subject = { id: number; name: string };
type Source = { title: string; subject: string; page: string; excerpt: string };
type Message = { id: number; role: "user" | "assistant"; content: string; created_at?: string; sources?: Source[] };
type Conversation = { id: number; title: string; mode: Mode; subject: number | null; subject_name: string; updated_at: string };

export default function LearningTutor() {
  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [subjects, setSubjects] = useState<Subject[]>([]);
  const [activeId, setActiveId] = useState<number | null>(null);
  const [messages, setMessages] = useState<Message[]>([]);
  const [subjectId, setSubjectId] = useState("");
  const [mode, setMode] = useState<Mode>("tutor");
  const [prompt, setPrompt] = useState("");
  const [loading, setLoading] = useState(true);
  const [sending, setSending] = useState(false);
  const [error, setError] = useState("");

  const loadConversations = useCallback(async () => {
    const response = await apiFetch("/schools/tutor/conversations/");
    if (!response.ok) throw new Error(await readApiError(response, "Unable to load tutor conversations."));
    const data = await response.json() as Conversation[];
    setConversations(data);
    return data;
  }, []);

  const loadSubjects = useCallback(async () => {
    const response = await apiFetch("/schools/academic/subjects/");
    if (!response.ok) return;
    const data = await response.json() as Subject[];
    setSubjects(Array.isArray(data) ? data : []);
  }, []);

  const loadConversation = useCallback(async (id: number) => {
    setError("");
    const response = await apiFetch("/schools/tutor/conversations/" + id + "/");
    if (!response.ok) throw new Error(await readApiError(response, "Unable to open this conversation."));
    const data = await response.json() as { messages: Message[] };
    setActiveId(id);
    setMessages(Array.isArray(data.messages) ? data.messages : []);
  }, []);

  useEffect(() => {
    let active = true;
    Promise.all([loadConversations(), loadSubjects()]).then(([items]) => {
      if (active && items.length) void loadConversation(items[0].id);
    }).catch(err => {
      if (active) setError(err instanceof Error ? err.message : "Unable to load the AI tutor.");
    }).finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [loadConversations, loadSubjects, loadConversation]);

  async function createConversation() {
    setError("");
    try {
      const response = await apiFetch("/schools/tutor/conversations/", {
        method: "POST",
        body: JSON.stringify({ mode, subject: subjectId || null }),
      });
      if (!response.ok) throw new Error(await readApiError(response, "Unable to start a learning conversation."));
      const conversation = await response.json() as Conversation;
      setMessages([]);
      setActiveId(conversation.id);
      await loadConversations();
    } catch (err) { setError(err instanceof Error ? err.message : "Unable to start a conversation."); }
  }

  async function sendMessage(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const content = prompt.trim();
    if (!content || !activeId || sending) return;
    setSending(true); setError(""); setPrompt("");
    const optimistic: Message = { id: -Date.now(), role: "user", content };
    setMessages(current => [...current, optimistic]);
    try {
      const response = await apiFetch("/schools/tutor/conversations/" + activeId + "/messages/", {
        method: "POST", body: JSON.stringify({ content }),
      });
      if (!response.ok) {
        const message = await readApiError(response, "The AI tutor could not answer this question.");
        setError(message);
        if (response.status === 503 || response.status === 502) {
          const detail = await apiFetch("/schools/tutor/conversations/" + activeId + "/");
          if (detail.ok) {
            const data = await detail.json() as { messages: Message[] };
            setMessages(data.messages || []);
          }
        }
        return;
      }
      const data = await response.json() as { user_message: Message; assistant_message: Message };
      setMessages(current => [...current.filter(item => item.id !== optimistic.id), data.user_message, data.assistant_message]);
      await loadConversations();
    } catch (err) {
      setError(err instanceof Error ? err.message : "The AI tutor could not answer this question.");
    } finally { setSending(false); }
  }

  return <section className="admin-panel learning-tutor">
    <div className="panel-heading"><div><span className="eyebrow">ZIM EDU AI LEARNING ASSISTANT</span><h2>Learn with your AI tutor</h2><p>Ask questions, work through concepts or generate original practice questions from approved school materials.</p></div><span className="tutor-status">AI-assisted</span></div>
    {error && <div className="admin-error" role="alert">{error}</div>}
    <div className="tutor-layout">
      <aside className="tutor-sidebar">
        <button className="button tutor-new" type="button" onClick={() => void createConversation()}>+ New conversation</button>
        <label>Subject focus<select value={subjectId} onChange={event => setSubjectId(event.target.value)}><option value="">Any subject</option>{subjects.map(item => <option key={item.id} value={item.id}>{item.name}</option>)}</select></label>
        <label>Learning mode<select value={mode} onChange={event => setMode(event.target.value as Mode)}><option value="tutor">Explain a topic</option><option value="practice">Practice questions</option></select></label>
        <div className="tutor-history-label">RECENT CONVERSATIONS</div>
        {loading ? <p className="table-empty">Loading…</p> : conversations.length === 0 ? <p className="tutor-empty-history">Your conversations will appear here.</p> : conversations.map(item => <button type="button" key={item.id} className={"tutor-history-item" + (activeId === item.id ? " active" : "")} onClick={() => void loadConversation(item.id)}><b>{item.title}</b><small>{item.mode === "practice" ? "Practice questions" : "Learning tutor"}{item.subject_name ? " · " + item.subject_name : ""}</small></button>)}
      </aside>
      <div className="tutor-chat">
        <div className="tutor-message-list" aria-live="polite">
          {messages.length === 0 && <div className="tutor-welcome"><span>✦</span><h3>What would you like to understand today?</h3><p>Try asking for a step-by-step explanation, a worked example or a short revision quiz.</p></div>}
          {messages.map(message => <article key={message.id} className={"tutor-message " + message.role}><div className="tutor-message-role">{message.role === "assistant" ? "ZIM EDU TUTOR" : "YOU"}</div><div className="tutor-message-content">{message.content}</div>{message.sources?.length ? <div className="tutor-sources"><b>School resource references</b>{message.sources.map((source, index) => <div className="tutor-source" key={source.title + index}><strong>[S{index + 1}] {source.title}</strong><small>{[source.subject, source.page].filter(Boolean).join(" · ")}</small><p>{source.excerpt}</p></div>)}</div> : null}</article>)}
          {sending && <div className="tutor-thinking">Your tutor is preparing an explanation…</div>}
        </div>
        <form className="tutor-composer" onSubmit={sendMessage}>
          <textarea value={prompt} onChange={event => setPrompt(event.target.value)} placeholder={mode === "practice" ? "Tell your tutor which topic you want to practise…" : "Ask a question about a topic, concept or example…"} rows={3} maxLength={4000} disabled={!activeId || sending}/>
          <div><small>AI-generated guidance can contain mistakes. Verify important facts with your teacher and official syllabus materials.</small><button className="button" type="submit" disabled={!activeId || !prompt.trim() || sending}>{sending ? "Thinking…" : "Send question"}</button></div>
        </form>
      </div>
    </div>
  </section>;
}
