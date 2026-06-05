import { useState } from "react";
import { Link } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Upload, Settings2 } from "lucide-react";
import { listClients } from "@/api/clients";
import { listTemplates, uploadTemplate } from "@/api/templates";
import { extractApiError } from "@/api/client";
import { Button } from "@/components/ui/Button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/Card";
import { Input, Label, Select } from "@/components/ui/Input";
import { StatusBadge } from "@/components/ui/StatusBadge";
import { FileDrop } from "@/components/FileDrop";
import { useToast } from "@/components/Toast";
import { formatDate, shortId } from "@/lib/utils";

export function TemplatesPage() {
  const qc = useQueryClient();
  const toast = useToast();
  const [clientId, setClientId] = useState("");
  const [name, setName] = useState("");
  const [pendingFile, setPendingFile] = useState<File | null>(null);

  const { data: clients } = useQuery({ queryKey: ["clients"], queryFn: listClients });
  const { data: templates, isLoading } = useQuery({
    queryKey: ["templates"],
    queryFn: () => listTemplates(),
    refetchInterval: (q) => {
      const list = q.state.data;
      if (!list) return false;
      return list.some((t) =>
        ["pending_prep", "analyzing"].includes(t.status)
      )
        ? 2000
        : false;
    },
  });

  const uploadMut = useMutation({
    mutationFn: (file: File) => uploadTemplate(file, clientId, name),
    onSuccess: (data) => {
      qc.invalidateQueries({ queryKey: ["templates"] });
      setPendingFile(null);
      setName("");
      if (data.duplicate) {
        toast.push("info", "This template was already uploaded.");
      } else {
        toast.push("success", "Template uploaded. Analyzing in background.");
      }
    },
    onError: (err) => toast.push("error", extractApiError(err)),
  });

  const canUpload = pendingFile && clientId && name.trim();

  return (
    <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
      <div className="lg:col-span-1">
        <Card>
          <CardHeader>
            <CardTitle>Upload template</CardTitle>
          </CardHeader>
          <CardContent className="flex flex-col gap-3">
            <div>
              <Label htmlFor="tpl-client">Client</Label>
              <Select
                id="tpl-client"
                value={clientId}
                onChange={(e) => setClientId(e.target.value)}
              >
                <option value="">Select a client…</option>
                {clients?.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.name}
                  </option>
                ))}
              </Select>
            </div>
            <div>
              <Label htmlFor="tpl-name">Template name</Label>
              <Input
                id="tpl-name"
                value={name}
                onChange={(e) => setName(e.target.value)}
                placeholder="Standard Acme Resume"
              />
            </div>
            {pendingFile ? (
              <div className="text-sm text-slate-700 bg-slate-100 rounded p-2">
                Selected: <span className="font-mono">{pendingFile.name}</span>
              </div>
            ) : (
              <FileDrop
                onFile={setPendingFile}
                accept={{
                  "application/vnd.openxmlformats-officedocument.wordprocessingml.document":
                    [".docx"],
                }}
                label="Drop a DOCX template"
              />
            )}
            <Button
              disabled={!canUpload || uploadMut.isPending}
              onClick={() => pendingFile && uploadMut.mutate(pendingFile)}
            >
              <Upload className="h-4 w-4" />
              {uploadMut.isPending ? "Uploading…" : "Upload"}
            </Button>
          </CardContent>
        </Card>
      </div>

      <div className="lg:col-span-2">
        <Card>
          <CardHeader>
            <CardTitle>Templates</CardTitle>
          </CardHeader>
          <CardContent>
            {isLoading ? (
              <p className="text-sm text-slate-500">Loading…</p>
            ) : !templates || templates.length === 0 ? (
              <p className="text-sm text-slate-500">No templates yet.</p>
            ) : (
              <table className="w-full text-sm">
                <thead className="text-left text-slate-500">
                  <tr>
                    <th className="font-medium py-2">Name</th>
                    <th className="font-medium py-2">Status</th>
                    <th className="font-medium py-2">Uploaded</th>
                    <th className="font-medium py-2"></th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {templates.map((t) => (
                    <tr key={t.id}>
                      <td className="py-2">
                        <div className="font-medium">{t.name}</div>
                        <div className="text-xs text-slate-500 font-mono">{shortId(t.id)}</div>
                      </td>
                      <td className="py-2">
                        <StatusBadge status={t.status} />
                        {t.error && (
                          <div className="text-xs text-rose-700 mt-1 max-w-xs">{t.error}</div>
                        )}
                      </td>
                      <td className="py-2 text-slate-500">{formatDate(t.created_at)}</td>
                      <td className="py-2 text-right">
                        {(t.status === "awaiting_confirmation" || t.status === "ready") && (
                          <Link to={`/templates/${t.id}/prep`}>
                            <Button variant="secondary" size="sm">
                              <Settings2 className="h-3.5 w-3.5" />
                              {t.status === "ready" ? "Edit" : "Confirm"}
                            </Button>
                          </Link>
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
    </div>
  );
}
