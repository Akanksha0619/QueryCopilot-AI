"use client";
import { loader } from "@monaco-editor/react";
import { Check, Copy, Download, Maximize2, Minimize2, Play, RotateCcw, Save, WandSparkles, X, Trash2 } from "lucide-react";
import dynamic from "next/dynamic";
import { useEffect, useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Modal } from "@/components/ui/modal";
import { codeFileName, LANGUAGE_LABEL } from "@/lib/code-file";
import { executionService, type PythonResult, type SqlResult } from "@/services/execution-service";
import type { OutputType, Validation } from "@/types/api";

loader.config({ paths: { vs: "/monaco/vs" } });
const Editor = dynamic(() => import("@monaco-editor/react"), { ssr: false, loading: () => <div role="status" className="h-48 animate-pulse bg-[#101218] p-4 text-xs text-muted-foreground">Loading editor…</div> });

function EditorSurface({ code, language, onChange, expanded = false }: { code: string; language: OutputType; onChange: (value: string) => void; expanded?: boolean }) {
  const height = expanded ? "min(72vh, 760px)" : Math.min(460, Math.max(200, code.split("\n").length * 20 + 26));
  return <Editor height={height} language={language} theme="vs-dark" value={code} onChange={(value) => onChange(value ?? "")}
    options={{ readOnly: false, minimap: { enabled: false }, lineNumbers: "on", scrollBeyondLastLine: false, wordWrap: "on", automaticLayout: true, fontSize: 13,
      lineHeight: 21, padding: { top: 14, bottom: 14 }, renderLineHighlight: "line", glyphMargin: false, folding: true, contextmenu: true,
      tabSize: 4, insertSpaces: true, scrollbar: { verticalScrollbarSize: 8, horizontalScrollbarSize: 8 } }} />;
}

function ResultPanel({ result, onClear }: { result: PythonResult | SqlResult | null; onClear: () => void }) {
  if (!result) return null;
  const passed = result.status === "success";
  return <section className="border-t border-border/80 bg-[#0e1015] p-3 sm:p-4" aria-label="Execution output">
    <div className="mb-3 flex items-center gap-2"><span className={`size-2 rounded-full ${passed ? "bg-success" : "bg-danger"}`} /><strong className="text-xs">{passed ? "Completed" : result.status.replaceAll("_", " ")}</strong>
      <span className="text-[11px] text-muted-foreground">{result.execution_time_ms} ms</span><Button variant="ghost" className="ml-auto h-7 min-h-7 gap-1 px-2 text-xs" onClick={onClear}><Trash2 size={13} />Clear output</Button></div>
    {result.error && <p className="mb-2 whitespace-pre-wrap text-xs text-danger">{result.error}</p>}
    {"stdout" in result && <>
      {result.stdout && <pre className="max-h-64 overflow-auto whitespace-pre-wrap rounded-lg bg-black/30 p-3 font-mono text-xs text-foreground">{result.stdout}</pre>}
      {result.stderr && <pre className="mt-2 max-h-64 overflow-auto whitespace-pre-wrap rounded-lg bg-danger/5 p-3 font-mono text-xs text-danger">{result.stderr}</pre>}
      {result.exit_code !== null && <p className="mt-2 text-[10px] text-muted-foreground">Exit code: {result.exit_code}</p>}
    </>}
    {"columns" in result && <>
      {result.columns.length === 0 ? <p className="text-xs text-muted-foreground">No rows returned.</p> : <div className="max-h-72 overflow-auto rounded-lg border border-border/80">
        <table className="w-full min-w-max border-collapse text-left text-xs"><thead className="sticky top-0 bg-[#191c24]"><tr>{result.columns.map((column) => <th key={column} className="border-b border-border px-3 py-2 font-semibold">{column}</th>)}</tr></thead>
          <tbody>{result.rows.map((row, ri) => <tr key={ri} className="even:bg-white/[0.025]">{row.map((value, ci) => <td key={ci} className="max-w-80 border-b border-border/50 px-3 py-2 align-top">{value === null ? <span className="text-muted-foreground italic">NULL</span> : String(value)}</td>)}</tr>)}</tbody></table>
      </div>}
      <p className="mt-2 text-[10px] text-muted-foreground">{result.row_count} row{result.row_count === 1 ? "" : "s"}{result.truncated ? " · results truncated" : ""}</p>
    </>}
    {result.validation && !result.validation.passed && <ul className="mt-2 list-inside list-disc text-xs text-danger">{result.validation.errors.map((issue, index) => <li key={index}>{issue.message}</li>)}</ul>}
  </section>;
}

export function CodeViewer({ code, language, id, conversationId, editedCode, aiEditedCode }: { code: string; language: OutputType; id: string; conversationId: string; editedCode?: string | null; aiEditedCode?: string | null }) {
  const queryClient = useQueryClient();
  const [current, setCurrent] = useState(aiEditedCode ?? editedCode ?? code);
  const [expanded, setExpanded] = useState(false);
  const [copied, setCopied] = useState(false);
  const [running, setRunning] = useState(false);
  const [result, setResult] = useState<PythonResult | SqlResult | null>(null);
  const [stdin, setStdin] = useState("");
  const [editOpen, setEditOpen] = useState(false);
  const [instruction, setInstruction] = useState("");
  const [editing, setEditing] = useState(false);
  const [saving, setSaving] = useState(false);
  const [editError, setEditError] = useState("");
  const [validation, setValidation] = useState<Validation | null>(null);
  useEffect(() => { setCurrent(aiEditedCode ?? editedCode ?? code); }, [id, code, editedCode, aiEditedCode]);
  const reset = () => { setCurrent(code); setResult(null); setValidation(null); };
  const copy = async () => { try { await navigator.clipboard.writeText(current); setCopied(true); window.setTimeout(() => setCopied(false), 1800); toast.success("Code copied to clipboard"); } catch { toast.error("Copy failed. Select the code and copy it manually."); } };
  const download = () => { const url = URL.createObjectURL(new Blob([current], { type: "text/plain" })); const link = document.createElement("a"); link.href = url; link.download = codeFileName(language, id); link.click(); window.setTimeout(() => URL.revokeObjectURL(url), 1000); };
  const run = async () => { setRunning(true); setResult(null); try { setResult(language === "python" ? await executionService.runPython(current, stdin) : await executionService.runSql(current)); }
    catch (error) { setResult({ status: "failed", stdout: "", stderr: "", error: error instanceof Error ? error.message : "Execution failed.", exit_code: null, execution_time_ms: 0 }); }
    finally { setRunning(false); } };
  const save = async () => { setSaving(true); try { await executionService.save(conversationId, id, current); await queryClient.invalidateQueries({ queryKey: ["messages", conversationId] }); toast.success("Code changes saved"); } catch (error) { toast.error(error instanceof Error ? error.message : "Could not save changes."); } finally { setSaving(false); } };
  const aiEdit = async () => { setEditing(true); setEditError(""); try { const response = await executionService.edit({ conversation_id: conversationId, message_id: id, instruction, current_code: current, idempotency_key: crypto.randomUUID() });
      if (response.status !== "approved" || !response.code || response.output_type !== language) { setEditError(response.message || "The Super Agent did not approve an edit."); setValidation(response.validation ?? null); return; }
      setCurrent(response.code); setValidation(response.validation ?? null); setEditOpen(false); setInstruction(""); await queryClient.invalidateQueries({ queryKey: ["messages", conversationId] }); toast.success("AI edit is ready to review");
    } catch (error) { setEditError(error instanceof Error ? error.message : "AI edit failed."); } finally { setEditing(false); } };
  const changed = current !== code;
  return <div className="overflow-hidden border-t border-border/80">
    <div className="flex min-h-11 flex-wrap items-center gap-1.5 border-b border-border/80 bg-[#111319] px-3 py-2 sm:px-4">
      <span className="mr-auto inline-flex items-center gap-2 text-[11px] font-semibold text-foreground/90"><span className="size-2 rounded-full bg-primary" />{LANGUAGE_LABEL[language]}<span className="font-normal text-muted-foreground">· {changed ? "edited" : "generated code"}</span></span>
      <Button variant="primary" className="h-8 min-h-8 gap-1.5 px-2.5 text-[11px]" onClick={run} disabled={running}><Play size={13} fill="currentColor" />{running ? "Running…" : language === "sql" ? "Run SQL" : "Run Code"}</Button>
      <Button variant="ghost" className="h-8 min-h-8 gap-1 px-2 text-[11px]" onClick={() => { setEditError(""); setEditOpen(true); }}><WandSparkles size={14} />AI Edit</Button>
      <Button variant="ghost" className="h-8 min-h-8 gap-1 px-2 text-[11px]" onClick={save} disabled={saving || !changed}><Save size={13} />{saving ? "Saving…" : "Save Changes"}</Button>
      <Button variant="ghost" className="h-8 min-h-8 gap-1 px-2 text-[11px]" onClick={reset} disabled={!changed}><RotateCcw size={13} />Reset Code</Button>
      <Button variant="ghost" className="h-8 min-h-8 gap-1 px-2 text-[11px]" aria-label="Copy code" onClick={copy}>{copied ? <Check size={14} /> : <Copy size={14} />}<span className="hidden sm:inline">Copy</span></Button>
      <Button variant="ghost" className="size-8 min-h-8 px-0 text-muted-foreground" aria-label="Download code" onClick={download}><Download size={15} /></Button>
      <Button variant="ghost" className="size-8 min-h-8 px-0 text-muted-foreground" aria-label="Expand editor" onClick={() => setExpanded(true)}><Maximize2 size={14} /></Button>
    </div>
    {language === "python" && <div className="border-b border-border/70 bg-[#101218] px-3 py-2"><label htmlFor={`stdin-${id}`} className="mb-1 block text-[10px] font-medium text-muted-foreground">Sample input <span className="font-normal">· one input value per line</span></label><textarea id={`stdin-${id}`} value={stdin} onChange={(event) => setStdin(event.target.value)} rows={2} maxLength={10_000} placeholder="Optional input() values" className="w-full resize-y rounded-md border border-border bg-black/20 px-2.5 py-1.5 font-mono text-xs outline-none focus:border-primary/50" /></div>}
    <div className="bg-[#101218]"><EditorSurface code={current} language={language} onChange={setCurrent} /></div>
    {validation && <div className="border-t border-border/70 bg-warning/5 px-4 py-2 text-xs text-warning">AI edit validation: {validation.passed ? "passed" : validation.errors.map((item) => item.message).join(" · ")}</div>}
    <ResultPanel result={result} onClear={() => setResult(null)} />
    {expanded && <Modal title={`${LANGUAGE_LABEL[language]} editor`} hideHeading onClose={() => setExpanded(false)} className="h-[min(88vh,900px)] w-[min(1100px,calc(100vw-2rem))] max-w-none p-0"><div className="flex h-full min-h-0 flex-col overflow-hidden rounded-2xl">
      <div className="flex min-h-12 items-center justify-end border-b border-border px-4"><h2 className="mr-auto text-sm font-semibold">{LANGUAGE_LABEL[language]} editor</h2><Button variant="ghost" className="size-8 px-0" aria-label="Close expanded editor" onClick={() => setExpanded(false)}><X size={16} /></Button></div>
      <div className="min-h-0 flex-1 bg-[#101218]"><EditorSurface code={current} language={language} onChange={setCurrent} expanded /></div><div className="flex justify-end border-t border-border bg-card p-3"><Button variant="outline" onClick={() => setExpanded(false)}><Minimize2 size={14} />Collapse editor</Button></div></div></Modal>}
    {editOpen && <Modal title="Ask the Super Agent to edit this code" onClose={() => setEditOpen(false)}><label htmlFor={`edit-${id}`} className="mb-2 block text-xs text-muted-foreground">Describe the change you want</label><textarea id={`edit-${id}`} value={instruction} onChange={(event) => setInstruction(event.target.value)} rows={4} maxLength={2000} placeholder="For example: handle empty input and add a helpful error message" className="w-full resize-y rounded-lg border border-border bg-background p-3 text-sm outline-none focus:border-primary/60" />
      {editError && <p role="alert" className="mt-3 text-xs text-danger">{editError}</p>}<div className="mt-4 flex justify-end gap-2"><Button variant="ghost" onClick={() => setEditOpen(false)}>Cancel</Button><Button onClick={aiEdit} disabled={editing || !instruction.trim()}><WandSparkles size={14} />{editing ? "Reviewing…" : "Apply edit"}</Button></div></Modal>}
  </div>;
}
