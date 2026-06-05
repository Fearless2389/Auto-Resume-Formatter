import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, Download, FileText, RotateCw, AlertCircle } from "lucide-react";
import { batchDownloadUrl, getBatch, listBatchResumes } from "@/api/batches";
import { docxDownloadUrl, pdfDownloadUrl, regenerateResume } from "@/api/generated";
import { extractApiError } from "@/api/client";
import { Button } from "@/components/ui/Button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/Card";
import { StatusBadge } from "@/components/ui/StatusBadge";
import { TextArea } from "@/components/ui/Input";
import { useToast } from "@/components/Toast";
import type { GeneratedResume } from "@/api/types";

export function BatchStatusPage() {
  const { batchId } = useParams<{ batchId: string }>();
  const qc = useQueryClient();
  const toast = useToast();
  const [regenFor, setRegenFor] = useState<string | null>(null);
  const [note, setNote] = useState("");

  const { data: batch } = useQuery({
    queryKey: ["batch", batchId],
    queryFn: () => getBatch(batchId!),
    enabled: !!batchId,
    refetchInterval: (q) =>
      q.state.data && ["queued", "running"].includes(q.state.data.status) ? 800 : false,
  });

  const { data: resumes } = useQuery({
    queryKey: ["batch-resumes", batchId],
    queryFn: () => listBatchResumes(batchId!),
    enabled: !!batchId,
    refetchInterval: (q) =>
      q.state.data && q.state.data.some((r: GeneratedResume) => r.status === "rendering" || r.status === "pending")
        ? 1500
        : false,
  });

  const regenMut = useMutation({
    mutationFn: ({ id, note }: { id: string; note: string }) =>
      regenerateResume(id, note || undefined),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["batch-resumes", batchId] });
      toast.push("success", "Regeneration queued.");
      setRegenFor(null);
      setNote("");
    },
    onError: (err) => toast.push("error", extractApiError(err)),
  });

  if (!batch) {
    return <p className="text-sm text-slate-500">Loading…</p>;
  }

  const pct = batch.total === 0 ? 0 : Math.round(((batch.completed + batch.failed) / batch.total) * 100);

  return (
    <div className="flex flex-col gap-4">
      <Link
        to="/batches"
        className="inline-flex items-center gap-1 text-sm text-slate-600 hover:text-slate-900"
      >
        <ArrowLeft className="h-4 w-4" />
        Back to batches
      </Link>

      <Card>
        <CardHeader>
          <div className="flex items-center justify-between">
            <CardTitle>Batch {batch.id.slice(0, 8)}</CardTitle>
            <StatusBadge status={batch.status} />
          </div>
        </CardHeader>
        <CardContent>
          <div className="flex items-center justify-between mb-2 text-sm text-slate-600">
            <span>
              {batch.completed} completed · {batch.failed} failed · {batch.total} total
            </span>
            <span>{pct}%</span>
          </div>
          <div className="h-2 bg-slate-100 rounded">
            <div className="h-full bg-brand-500 rounded transition-all" style={{ width: `${pct}%` }} />
          </div>

          {batch.error && (
            <div className="mt-4 bg-rose-50 border border-rose-200 rounded p-3 text-sm text-rose-800 flex items-start gap-2">
              <AlertCircle className="h-4 w-4 mt-0.5 shrink-0" />
              {batch.error}
            </div>
          )}

          {batch.output_zip_path && (
            <div className="mt-4">
              <a href={batchDownloadUrl(batch.id)}>
                <Button variant="secondary">
                  <Download className="h-4 w-4" />
                  Download ZIP
                </Button>
              </a>
            </div>
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Generated resumes</CardTitle>
        </CardHeader>
        <CardContent>
          {!resumes || resumes.length === 0 ? (
            <p className="text-sm text-slate-500">No resumes generated yet.</p>
          ) : (
            <table className="w-full text-sm">
              <thead className="text-left text-slate-500">
                <tr>
                  <th className="py-2">Filename</th>
                  <th className="py-2">Status</th>
                  <th className="py-2"></th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {resumes.map((r) => (
                  <tr key={r.id}>
                    <td className="py-2 font-mono text-xs">{r.filename}</td>
                    <td className="py-2">
                      <StatusBadge status={r.status} />
                      {r.error && (
                        <div className="text-xs text-rose-700 mt-1 max-w-md">{r.error}</div>
                      )}
                      {r.hallucination_report && (
                        <div className="text-xs text-amber-800 mt-1 max-w-md">
                          Hallucination report present — see details.
                        </div>
                      )}
                    </td>
                    <td className="py-2 text-right">
                      <div className="flex items-center justify-end gap-2">
                        {r.status === "ready" && r.docx_path && (
                          <a href={docxDownloadUrl(r.id)}>
                            <Button variant="secondary" size="sm">
                              <FileText className="h-3.5 w-3.5" />
                              DOCX
                            </Button>
                          </a>
                        )}
                        {r.status === "ready" && r.pdf_path && (
                          <a href={pdfDownloadUrl(r.id)}>
                            <Button variant="secondary" size="sm">
                              <FileText className="h-3.5 w-3.5" />
                              PDF
                            </Button>
                          </a>
                        )}
                        {r.status !== "expired" && (
                          <Button
                            variant="ghost"
                            size="sm"
                            onClick={() => {
                              setRegenFor(regenFor === r.id ? null : r.id);
                              setNote("");
                            }}
                          >
                            <RotateCw className="h-3.5 w-3.5" />
                            Regenerate
                          </Button>
                        )}
                      </div>
                      {regenFor === r.id && (
                        <div className="mt-2 flex flex-col gap-2 items-stretch">
                          <TextArea
                            placeholder="Optional reviewer note (e.g. make summary more technical)"
                            value={note}
                            onChange={(e) => setNote(e.target.value)}
                          />
                          <div className="flex justify-end gap-2">
                            <Button
                              variant="ghost"
                              size="sm"
                              onClick={() => {
                                setRegenFor(null);
                                setNote("");
                              }}
                            >
                              Cancel
                            </Button>
                            <Button
                              size="sm"
                              onClick={() => regenMut.mutate({ id: r.id, note })}
                              disabled={regenMut.isPending}
                            >
                              {regenMut.isPending ? "Submitting…" : "Submit"}
                            </Button>
                          </div>
                        </div>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
