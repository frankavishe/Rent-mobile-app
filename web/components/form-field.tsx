import { Label } from "@/components/ui/label";

/** A label, a control and its error, stacked. */
export function Field({ id, label, error, hint, children }: { id: string; label: string; error?: string; hint?: string; children: React.ReactNode }) {
  return (
    <div className="flex flex-col gap-1.5">
      <Label htmlFor={id}>{label}</Label>
      {children}
      {hint && <p className="text-xs text-muted-foreground">{hint}</p>}
      {error && <p role="alert" className="text-sm text-destructive" data-error-for={id}>{error}</p>}
    </div>
  );
}

export const selectClass = "h-8 w-full rounded-lg border border-input bg-transparent px-2.5 text-sm";
