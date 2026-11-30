"use client";
import { Check, Loader2, Mic, Square, Upload } from "lucide-react";
import { useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import { useVoiceRecorder } from "@/hooks/use-voice-recorder";
import { formatDuration } from "@/lib/code-file";
import { transcribe } from "@/services/voice-service";

export function VoiceRecorder({ onTranscript, disabled }: { onTranscript: (text: string) => void; disabled?: boolean }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [fileName, setFileName] = useState<string | null>(null);
  const file = useRef<HTMLInputElement>(null);
  const submit = async (audio: Blob, name: string) => {
    setBusy(true);
    setError(null);
    setFileName(name);
    try { onTranscript((await transcribe(audio, name)).text); }
    catch (e) { setFileName(null); setError(e instanceof Error ? e.message : "Transcription failed."); }
    finally { setBusy(false); }
  };
  const { recording, starting, seconds, start, stop } = useVoiceRecorder((blob) => submit(blob, "recording.webm"), setError);
  return (
    <div className="flex min-w-0 flex-1 flex-wrap items-center gap-2">
      {recording ? (
        <Button variant="danger" className="h-9 rounded-xl bg-danger/15 px-3 text-danger ring-1 ring-danger/25 hover:bg-danger/20" aria-label={`Stop recording at ${formatDuration(seconds)}`} onClick={stop}>
          <span className="relative mr-0.5 flex size-2"><span className="absolute inline-flex size-full animate-ping rounded-full bg-danger opacity-50 motion-reduce:animate-none" /><span className="relative inline-flex size-2 rounded-full bg-danger" /></span>
          <span className="tabular-nums">{formatDuration(seconds)}</span><Square size={13} fill="currentColor" />Stop
        </Button>
      ) : (
        <Button variant="outline" className="h-9 rounded-xl border-border bg-surface-soft px-3 text-xs text-foreground/90 hover:border-primary/30 hover:bg-primary/[0.06]" aria-label={starting ? "Starting microphone" : "Record voice"} disabled={busy || disabled || starting}
          title={disabled ? "Choose SQL or Python first" : "Record a voice request"} onClick={() => { setError(null); setFileName(null); void start(); }}>
          {starting ? <Loader2 size={15} className="animate-spin text-primary" /> : <Mic size={15} className="text-primary" />}
          <span>{starting ? "Starting…" : "Voice"}</span>
        </Button>
      )}
      <Button variant="outline" className="h-9 rounded-xl border-border bg-surface-soft px-3 text-xs text-foreground/90 hover:border-primary/30 hover:bg-primary/[0.06]" aria-label="Upload audio" disabled={busy || recording || starting || disabled}
        title={disabled ? "Choose SQL or Python first" : "Upload an audio file"} onClick={() => file.current?.click()}>
        <Upload size={14} className="text-muted-foreground" /><span>Upload audio</span>
      </Button>
      <input ref={file} type="file" accept="audio/*" aria-label="Audio file" className="hidden"
        onChange={(event) => { const selected = event.target.files?.[0]; if (selected) void submit(selected, selected.name); event.target.value = ""; }} />
      {busy && <span role="status" className="inline-flex min-w-0 items-center gap-1.5 text-[10px] text-primary"><Loader2 size={13} className="animate-spin" />Transcribing…</span>}
      {!busy && !error && fileName && <span className="inline-flex min-w-0 items-center gap-1 text-[10px] text-success"><Check size={12} /><span className="max-w-36 truncate">{fileName}</span></span>}
      {error && <span role="alert" className="basis-full text-[11px] leading-relaxed text-danger">{error}</span>}
      {recording && <span className="sr-only">Recording microphone input</span>}
    </div>
  );
}
