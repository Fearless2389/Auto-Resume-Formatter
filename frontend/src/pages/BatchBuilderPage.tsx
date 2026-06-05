import { useMemo, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Play } from "lucide-react";
import { listEmployees } from "@/api/employees";
import { listTemplates } from "@/api/templates";
import { createBatch, listBatches } from "@/api/batches";
import { extractApiError } from "@/api/client";
import { Button } from "@/components/ui/Button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/Card";
import { Label, Select } from "@/components/ui/Input";
import { StatusBadge } from "@/components/ui/StatusBadge";
import { useToast } from "@/components/Toast";
import { formatDate, shortId } from "@/lib/utils";

function uuidish(): string {
  return `req-${Date.now()}-${Math.random().toString(36).slice(2, 10)}`;
}

export function BatchBuilderPage() {
  const navigate = useNavigate();
  const qc = useQueryClient();
  const toast = useToast();

  const { data: employees } = useQuery({ queryKey: ["employees"], queryFn: listEmployees });
  const { data: templates } = useQuery({
    queryKey: ["templates"],
    queryFn: () => listTemplates(),
  });
  const { data: batches } = useQuery({
    queryKey: ["batches"],
    queryFn: listBatches,
    refetchInterval: (q) => {
      const list = q.state.data;
      return list && list.some((b) => ["queued", "running"].includes(b.status)) ? 2000 : false;
    },
  });

  const [templateId, setTemplateId] = useState("");
  const [selected, setSelected] = useState<Set<string>>(new Set());
  const [generatePdf, setGeneratePdf] = useState(false);

  const readyEmployees = useMemo(
    () => (employees ?? []).filter((e) => e.parse_status === "ready"),
    [employees]
  );
  const readyTemplates = useMemo(
    () => (templates ?? []).filter((t) => t.status === "ready"),
    [templates]
  );

  const submitMut = useMutation({
    mutationFn: () =>
      createBatch({
        template_id: templateId,
        employee_ids: Array.from(selected),
        generate_pdf: generatePdf,
        client_request_id: uuidish(),
      }),
    onSuccess: (data) => {
      qc.invalidateQueries({ queryKey: ["batches"] });
      toast.push("success", "Batch queued.");
      navigate(`/batches/${data.id}`);
    },
    onError: (err) => toast.push("error", extractApiError(err)),
  });

  const toggle = (id: string) =>
    setSelected((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });

  const canSubmit = templateId && selected.size > 0;

  return (
    <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
      <div className="lg:col-span-2 flex flex-col gap-6">
        <Card>
          <CardHeader>
            <CardTitle>New batch</CardTitle>
          </CardHeader>
          <CardContent className="flex flex-col gap-4">
            <div>
              <Label>Template</Label>
              <Select value={templateId} onChange={(e) => setTemplateId(e.target.value)}>
                <option value="">Select a ready template…</option>
                {readyTemplates.map((t) => (
                  <option key={t.id} value={t.id}>
                    {t.name}
                  </option>
                ))}
              </Select>
              {readyTemplates.length === 0 && (
                <p className="text-xs text-slate-500 mt-1">
                  No templates are ready yet. Upload and confirm one first.
                </p>
              )}
            </div>

            <div>
              <Label>Employees ({selected.size} selected)</Label>
              {readyEmployees.length === 0 ? (
                <p className="text-sm text-slate-500">
                  No ready employees. Upload resumes and wait for parsing to complete.
                </p>
              ) : (
                <div className="border border-slate-200 rounded max-h-80 overflow-auto">
                  {readyEmployees.map((e) => (
                    <label
                      key={e.id}
                      className="flex items-center gap-2 px-3 py-2 border-b border-slate-100 last:border-0 hover:bg-slate-50 cursor-pointer"
                    >
                      <input
                        type="checkbox"
                        checked={selected.has(e.id)}
                        onChange={() => toggle(e.id)}
                      />
                      <span className="font-medium text-sm">{e.name}</span>
                      <span className="text-xs text-slate-400 font-mono ml-auto">
                        {shortId(e.id)}
                      </span>
                    </label>
                  ))}
                </div>
              )}
            </div>

            <label className="flex items-center gap-2 text-sm">
              <input
                type="checkbox"
                checked={generatePdf}
                onChange={(e) => setGeneratePdf(e.target.checked)}
              />
              Also produce PDF outputs (requires LibreOffice on the server)
            </label>

            <div className="flex justify-end">
              <Button
                disabled={!canSubmit || submitMut.isPending}
                onClick={() => submitMut.mutate()}
              >
                <Play className="h-4 w-4" />
                {submitMut.isPending ? "Queuing…" : "Generate"}
              </Button>
            </div>
          </CardContent>
        </Card>
      </div>

      <div className="lg:col-span-1">
        <Card>
          <CardHeader>
            <CardTitle>Recent batches</CardTitle>
          </CardHeader>
          <CardContent>
            {!batches || batches.length === 0 ? (
              <p className="text-sm text-slate-500">No batches yet.</p>
            ) : (
              <ul className="divide-y divide-slate-100">
                {batches.slice(0, 15).map((b) => (
                  <li key={b.id} className="py-2">
                    <Link
                      to={`/batches/${b.id}`}
                      className="flex items-center justify-between hover:text-brand-700"
                    >
                      <div>
                        <div className="text-sm font-medium">
                          {b.completed}/{b.total}
                        </div>
                        <div className="text-xs text-slate-500">{formatDate(b.created_at)}</div>
                      </div>
                      <StatusBadge status={b.status} />
                    </Link>
                  </li>
                ))}
              </ul>
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
