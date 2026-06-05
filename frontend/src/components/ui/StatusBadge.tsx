import { cn } from "@/lib/utils";

type AnyStatus = string;

const styleByStatus: Record<string, string> = {
  pending: "bg-slate-100 text-slate-700",
  queued: "bg-slate-100 text-slate-700",
  parsing: "bg-blue-100 text-blue-800",
  analyzing: "bg-blue-100 text-blue-800",
  pending_prep: "bg-blue-100 text-blue-800",
  rendering: "bg-blue-100 text-blue-800",
  running: "bg-blue-100 text-blue-800",
  awaiting_confirmation: "bg-amber-100 text-amber-800",
  ready: "bg-emerald-100 text-emerald-800",
  completed: "bg-emerald-100 text-emerald-800",
  failed: "bg-rose-100 text-rose-800",
  partial: "bg-amber-100 text-amber-800",
  expired: "bg-slate-200 text-slate-600",
};

export function StatusBadge({ status }: { status: AnyStatus }) {
  return (
    <span
      className={cn(
        "inline-flex items-center rounded-full px-2 py-0.5 text-xs font-medium",
        styleByStatus[status] ?? "bg-slate-100 text-slate-700"
      )}
    >
      {status.replace(/_/g, " ")}
    </span>
  );
}
