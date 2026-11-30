"use client";
import { useCallback, useEffect, useRef, useState } from "react";
import { MAX_RECORDING_SECONDS } from "@/lib/constants";

export function useVoiceRecorder(onRecorded: (audio: Blob) => void, onError: (message: string) => void) {
  const [recording, setRecording] = useState(false);
  const [starting, setStarting] = useState(false);
  const [seconds, setSeconds] = useState(0);
  const recorder = useRef<MediaRecorder | null>(null);
  const timer = useRef<ReturnType<typeof setInterval> | null>(null);
  const handlers = useRef({ onRecorded, onError });
  useEffect(() => { handlers.current = { onRecorded, onError }; });

  const stop = useCallback(() => {
    if (timer.current) clearInterval(timer.current);
    if (recorder.current?.state === "recording") recorder.current.stop();
    setRecording(false);
  }, []);

  const start = useCallback(async () => {
    if (starting || recording) return;
    if (!navigator.mediaDevices || typeof MediaRecorder === "undefined") {
      handlers.current.onError("Recording is not supported in this browser. Upload an audio file instead.");
      return;
    }
    let stream: MediaStream | null = null;
    setStarting(true);
    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const active = new MediaRecorder(stream);
      const chunks: Blob[] = [];
      active.ondataavailable = (e) => { if (e.data.size > 0) chunks.push(e.data); };
      active.onstop = () => {
        active.stream.getTracks().forEach((t) => t.stop());
        setRecording(false);
        const audio = new Blob(chunks, { type: active.mimeType });
        if (audio.size === 0) handlers.current.onError("No audio data was captured. Check the selected microphone and try again.");
        else handlers.current.onRecorded(audio);
      };
      active.onerror = () => {
        active.stream.getTracks().forEach((t) => t.stop());
        setRecording(false);
        handlers.current.onError("The recording could not be completed. Try again.");
      };
      active.start();
      recorder.current = active;
      setSeconds(0);
      setRecording(true);
      let elapsed = 0;
      timer.current = setInterval(() => {
        elapsed += 1;
        setSeconds(elapsed);
        if (elapsed >= MAX_RECORDING_SECONDS) stop();
      }, 1000);
    } catch {
      stream?.getTracks().forEach((t) => t.stop());
      handlers.current.onError("Microphone access failed. Check the browser permission.");
    } finally {
      setStarting(false);
    }
  }, [recording, starting, stop]);

  useEffect(() => () => {
    if (timer.current) clearInterval(timer.current);
    if (recorder.current) {
      recorder.current.onstop = null;
      recorder.current.stream.getTracks().forEach((t) => t.stop());
    }
  }, []);

  return { recording, starting, seconds, start, stop };
}
