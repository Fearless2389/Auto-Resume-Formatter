import { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { AlertTriangle, ArrowLeft, Check, Plus, Trash2 } from "lucide-react";
import { confirmTemplate, getTemplate } from "@/api/templates";
import { extractApiError } from "@/api/client";
import { Button } from "@/components/ui/Button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/Card";
import { Input, Label, Select, TextArea } from "@/components/ui/Input";
import { StatusBadge } from "@/components/ui/StatusBadge";
import { useToast } from "@/components/Toast";
import type { MissingFieldPolicy, PlaceholderSchema, PlaceholderSpec } from "@/api/types";

interface PlaceholderRow extends PlaceholderSpec {
  name: string;
}

function schemaToRows(schema: PlaceholderSchema | null): PlaceholderRow[] {
  if (!schema) return [];
  return Object.entries(schema).map(([name, spec]) => ({ name, ...spec }));
}

function rowsToSchema(rows: PlaceholderRow[]): PlaceholderSchema {
  const out: PlaceholderSchema = {};
  for (const r of rows) {
    if (!r.name.trim()) continue;
    out[r.name.trim()] = {
      type: r.type,
      section_label: r.section_label,
      paragraph_index: r.paragraph_index,
      max_chars: r.max_chars ?? null,
      max_items: r.max_items ?? null,
    };
  }
  return out;
}

export function TemplatePrepPage() {
  const { templateId } = useParams<{ templateId: string }>();
  const navigate = useNavigate();
  const qc = useQueryClient();
  const toast = useToast();

  const { data: template, isLoading } = useQuery({
    queryKey: ["template", templateId],
    queryFn: () => getTemplate(templateId!),
    enabled: !!templateId,
    refetchInterval: (q) =>
      q.state.data && ["pending_prep", "analyzing"].includes(q.state.data.status) ? 2000 : false,
  });

  const [rows, setRows] = useState<PlaceholderRow[]>([]);
  const [policy, setPolicy] = useState<MissingFieldPolicy>("dash");
  const [customText, setCustomText] = useState("");

  useEffect(() => {
    if (!template) return;
    const base = template.placeholder_schema ?? template.suggested_schema;
    setRows(schemaToRows(base));
    setPolicy(template.missing_field_policy);
    setCustomText(template.missing_field_custom_text ?? "");
  }, [template]);

  const confirmMut = useMutation({
    mutationFn: () =>
      confirmTemplate(templateId!, {
        placeholder_schema: rowsToSchema(rows),
        missing_field_policy: policy,
        missing_field_custom_text: policy === "custom_text" ? customText : null,
      }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["templates"] });
      qc.invalidateQueries({ queryKey: ["template", templateId] });
      toast.push("success", "Template confirmed and ready for generation.");
      navigate("/templates");
    },
    onError: (err) => toast.push("error", extractApiError(err)),
  });

  if (isLoading || !template) {
    return <p className="text-sm text-slate-500">Loading…</p>;
  }

  const blocking = (template.template_warnings ?? []).filter((w) => w.severity === "block");
  const advisory = (template.template_warnings ?? []).filter((w) => w.severity !== "block");
  const stillAnalyzing =
    template.status === "pending_prep" || template.status === "analyzing";

  return (
    <div className="flex flex-col gap-4">
      <Link
        to="/templates"
        className="inline-flex items-center gap-1 text-sm text-slate-600 hover:text-slate-900"
      >
        <ArrowLeft className="h-4 w-4" />
        Back to templates
      </Link>

      <Card>
        <CardHeader>
          <div className="flex items-center justify-between">
            <CardTitle>{template.name}</CardTitle>
            <StatusBadge status={template.status} />
          </div>
        </CardHeader>
        <CardContent>
          {template.locked_by_batch_id && (
            <div className="bg-amber-50 border border-amber-200 rounded p-3 mb-4 text-sm text-amber-800">
              This template is locked because a batch is currently using it. Confirming is
              disabled until the batch completes.
            </div>
          )}

          {blocking.length > 0 && (
            <div className="bg-rose-50 border border-rose-200 rounded p-3 mb-4 space-y-2">
              {blocking.map((w, i) => (
                <div key={i} className="flex items-start gap-2 text-sm text-rose-900">
                  <AlertTriangle className="h-4 w-4 mt-0.5 shrink-0" />
                  <div>
                    <span className="font-medium">{w.code}:</span> {w.message}
                  </div>
                </div>
              ))}
            </div>
          )}

          {advisory.length > 0 && (
            <div className="bg-amber-50 border border-amber-200 rounded p-3 mb-4 space-y-2">
              {advisory.map((w, i) => (
                <div key={i} className="flex items-start gap-2 text-sm text-amber-900">
                  <AlertTriangle className="h-4 w-4 mt-0.5 shrink-0" />
                  <div>
                    <span className="font-medium">{w.code}:</span> {w.message}
                  </div>
                </div>
              ))}
            </div>
          )}

          {stillAnalyzing && (
            <p className="text-sm text-slate-500 mb-4">
              Analyzing template… polling for updates.
            </p>
          )}

          {!stillAnalyzing && (
            <>
              <div className="flex items-center justify-between mb-2">
                <h4 className="text-sm font-semibold text-slate-900">Placeholders</h4>
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={() =>
                    setRows([
                      ...rows,
                      { name: "new_field", type: "string", section_label: "" },
                    ])
                  }
                >
                  <Plus className="h-3.5 w-3.5" />
                  Add row
                </Button>
              </div>

              {rows.length === 0 ? (
                <p className="text-sm text-slate-500">
                  No placeholders detected. Add at least one before confirming.
                </p>
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full text-sm">
                    <thead className="text-left text-slate-500">
                      <tr>
                        <th className="py-2 pr-2">Name</th>
                        <th className="py-2 pr-2">Type</th>
                        <th className="py-2 pr-2">Section label</th>
                        <th className="py-2 pr-2">Paragraph #</th>
                        <th className="py-2 pr-2">Max chars</th>
                        <th className="py-2 pr-2">Max items</th>
                        <th className="py-2"></th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {rows.map((r, i) => (
                        <tr key={i}>
                          <td className="py-1 pr-2">
                            <Input
                              value={r.name}
                              onChange={(e) =>
                                setRows(
                                  rows.map((x, j) =>
                                    j === i ? { ...x, name: e.target.value } : x
                                  )
                                )
                              }
                            />
                          </td>
                          <td className="py-1 pr-2">
                            <Select
                              value={r.type}
                              onChange={(e) =>
                                setRows(
                                  rows.map((x, j) =>
                                    j === i
                                      ? { ...x, type: e.target.value as PlaceholderSpec["type"] }
                                      : x
                                  )
                                )
                              }
                            >
                              <option value="string">string</option>
                              <option value="list[string]">list[string]</option>
                            </Select>
                          </td>
                          <td className="py-1 pr-2">
                            <Input
                              value={r.section_label ?? ""}
                              onChange={(e) =>
                                setRows(
                                  rows.map((x, j) =>
                                    j === i ? { ...x, section_label: e.target.value } : x
                                  )
                                )
                              }
                            />
                          </td>
                          <td className="py-1 pr-2 w-24">
                            <Input
                              type="number"
                              value={r.paragraph_index ?? ""}
                              onChange={(e) =>
                                setRows(
                                  rows.map((x, j) =>
                                    j === i
                                      ? {
                                          ...x,
                                          paragraph_index:
                                            e.target.value === ""
                                              ? undefined
                                              : Number(e.target.value),
                                        }
                                      : x
                                  )
                                )
                              }
                            />
                          </td>
                          <td className="py-1 pr-2 w-24">
                            <Input
                              type="number"
                              value={r.max_chars ?? ""}
                              onChange={(e) =>
                                setRows(
                                  rows.map((x, j) =>
                                    j === i
                                      ? {
                                          ...x,
                                          max_chars:
                                            e.target.value === ""
                                              ? null
                                              : Number(e.target.value),
                                        }
                                      : x
                                  )
                                )
                              }
                            />
                          </td>
                          <td className="py-1 pr-2 w-24">
                            <Input
                              type="number"
                              value={r.max_items ?? ""}
                              onChange={(e) =>
                                setRows(
                                  rows.map((x, j) =>
                                    j === i
                                      ? {
                                          ...x,
                                          max_items:
                                            e.target.value === ""
                                              ? null
                                              : Number(e.target.value),
                                        }
                                      : x
                                  )
                                )
                              }
                            />
                          </td>
                          <td className="py-1 text-right">
                            <Button
                              variant="ghost"
                              size="sm"
                              onClick={() => setRows(rows.filter((_, j) => j !== i))}
                            >
                              <Trash2 className="h-3.5 w-3.5" />
                            </Button>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}

              <div className="mt-6 grid grid-cols-1 md:grid-cols-2 gap-4 border-t border-slate-200 pt-4">
                <div>
                  <Label>Missing-field policy</Label>
                  <Select
                    value={policy}
                    onChange={(e) => setPolicy(e.target.value as MissingFieldPolicy)}
                  >
                    <option value="dash">dash (—)</option>
                    <option value="blank">blank</option>
                    <option value="skip_section">skip section</option>
                    <option value="custom_text">custom text</option>
                  </Select>
                </div>
                {policy === "custom_text" && (
                  <div>
                    <Label>Custom text</Label>
                    <TextArea
                      value={customText}
                      onChange={(e) => setCustomText(e.target.value)}
                      placeholder="None available."
                    />
                  </div>
                )}
              </div>

              <div className="mt-6 flex justify-end">
                <Button
                  onClick={() => confirmMut.mutate()}
                  disabled={
                    rows.length === 0 ||
                    blocking.length > 0 ||
                    !!template.locked_by_batch_id ||
                    confirmMut.isPending
                  }
                >
                  <Check className="h-4 w-4" />
                  {confirmMut.isPending ? "Confirming…" : "Confirm & prep template"}
                </Button>
              </div>
            </>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
