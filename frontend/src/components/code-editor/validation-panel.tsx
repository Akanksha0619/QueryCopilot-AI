import { AlertTriangle, CheckCircle2, ChevronDown, ShieldCheck, XCircle } from "lucide-react";
import type { Validation } from "@/types/api";

export function ValidationPanel({ validation }: { validation: Validation }) {
  const passed = validation.passed;
  const hasDetails = validation.errors.length > 0 || validation.warnings.length > 0 || validation.checks.length > 0 || !!validation.note;
  const label = passed ? validation.warnings.length ? "Passed with warnings" : "Static validation passed" : "Static validation failed";
  return (
    <section aria-label="Validation results" className="border-t border-border/80 bg-surface-soft/45">
      <div className="flex flex-wrap items-center gap-x-3 gap-y-2 px-4 py-3 sm:px-5">
        <span className="grid size-8 shrink-0 place-items-center rounded-lg border border-border bg-surface-raised text-muted-foreground"><ShieldCheck size={15} /></span>
        <div className="min-w-0 flex-1">
          <p className="text-[10px] font-semibold uppercase tracking-[0.14em] text-muted-foreground">Governance review</p>
          <p className={`mt-0.5 flex items-center gap-1.5 text-xs font-semibold ${passed ? "text-success" : "text-danger"}`}>
            {passed ? <CheckCircle2 size={14} /> : <XCircle size={14} />}{label}
          </p>
        </div>
        <span className="rounded-full border border-border bg-surface-raised px-2 py-1 text-[9px] font-medium uppercase tracking-wide text-muted-foreground">Static only</span>
        {validation.errors.length > 0 && <span className="rounded-full bg-danger/10 px-2 py-1 text-[10px] font-medium text-danger">{validation.errors.length} {validation.errors.length === 1 ? "issue" : "issues"}</span>}
        {validation.warnings.length > 0 && <span className="rounded-full bg-warning/10 px-2 py-1 text-[10px] font-medium text-warning">{validation.warnings.length} {validation.warnings.length === 1 ? "warning" : "warnings"}</span>}
        {hasDetails && <details className="group basis-full border-t border-border/60 pt-2">
          <summary className="flex cursor-pointer list-none items-center gap-1.5 text-[11px] font-medium text-muted-foreground transition hover:text-foreground [&::-webkit-details-marker]:hidden">
            <ChevronDown size={13} className="transition-transform group-open:rotate-180" />Review details
          </summary>
          <div className="space-y-2 pb-1 pt-3">
            {validation.errors.map((error, index) => (
              <p key={`error-${index}`} className="flex items-start gap-2 rounded-lg border border-danger/15 bg-danger/[0.045] p-2.5 text-xs leading-relaxed text-danger">
                <XCircle size={14} className="mt-0.5 shrink-0" /><span>{error.line !== null ? `Line ${error.line}: ` : ""}{error.message} <code className="rounded bg-black/15 px-1 text-[10px]">{error.code}</code></span>
              </p>))}
            {validation.warnings.map((warning, index) => (
              <p key={`warning-${index}`} className="flex items-start gap-2 rounded-lg border border-warning/15 bg-warning/[0.045] p-2.5 text-xs leading-relaxed text-warning">
                <AlertTriangle size={14} className="mt-0.5 shrink-0" /><span>{warning.message}</span>
              </p>))}
            {!!validation.checks.length && <div>
              <p className="mb-1.5 text-[10px] font-medium uppercase tracking-wide text-muted-foreground">Checks performed</p>
              <ul className="flex flex-wrap gap-1.5">{validation.checks.map((check) => <li key={check} className="rounded-md border border-border bg-surface-raised px-2 py-1 text-[10px] text-foreground/75">{check}</li>)}</ul>
            </div>}
            {validation.note && <p className="text-[11px] leading-relaxed text-muted-foreground">{validation.note}</p>}
          </div>
        </details>}
      </div>
    </section>
  );
}
