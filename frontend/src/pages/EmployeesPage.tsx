import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { RotateCw } from "lucide-react";
import { listEmployees, reparseEmployee, uploadEmployee } from "@/api/employees";
import { extractApiError } from "@/api/client";
import { Button } from "@/components/ui/Button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/Card";
import { StatusBadge } from "@/components/ui/StatusBadge";
import { FileDrop } from "@/components/FileDrop";
import { useToast } from "@/components/Toast";
import { formatDate, shortId } from "@/lib/utils";

export function EmployeesPage() {
  const qc = useQueryClient();
  const toast = useToast();

  const { data: employees, isLoading } = useQuery({
    queryKey: ["employees"],
    queryFn: listEmployees,
    refetchInterval: (q) => {
      const list = q.state.data;
      if (!list) return false;
      return list.some((e) => e.parse_status === "pending" || e.parse_status === "parsing")
        ? 2000
        : false;
    },
  });

  const uploadMut = useMutation({
    mutationFn: uploadEmployee,
    onSuccess: (data) => {
      qc.invalidateQueries({ queryKey: ["employees"] });
      if (data.duplicate) {
        toast.push("info", "This resume was already uploaded.");
      } else {
        toast.push("success", "Upload received. Parsing in background.");
      }
    },
    onError: (err) => toast.push("error", extractApiError(err)),
  });

  const reparseMut = useMutation({
    mutationFn: reparseEmployee,
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["employees"] });
      toast.push("success", "Re-parse queued.");
    },
    onError: (err) => toast.push("error", extractApiError(err)),
  });

  return (
    <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
      <div className="lg:col-span-1">
        <Card>
          <CardHeader>
            <CardTitle>Upload resume</CardTitle>
          </CardHeader>
          <CardContent>
            <FileDrop
              onFile={(f) => uploadMut.mutate(f)}
              accept={{
                "application/pdf": [".pdf"],
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document": [".docx"],
              }}
              disabled={uploadMut.isPending}
              label={uploadMut.isPending ? "Uploading…" : "Drop a PDF or DOCX resume"}
            />
          </CardContent>
        </Card>
      </div>

      <div className="lg:col-span-2">
        <Card>
          <CardHeader>
            <CardTitle>Employees</CardTitle>
          </CardHeader>
          <CardContent>
            {isLoading ? (
              <p className="text-sm text-slate-500">Loading…</p>
            ) : !employees || employees.length === 0 ? (
              <p className="text-sm text-slate-500">No employees yet.</p>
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
                  {employees.map((e) => (
                    <tr key={e.id}>
                      <td className="py-2">
                        <div className="font-medium">{e.name}</div>
                        <div className="text-xs text-slate-500 font-mono">{shortId(e.id)}</div>
                      </td>
                      <td className="py-2">
                        <StatusBadge status={e.parse_status} />
                        {e.parse_error && (
                          <div className="text-xs text-rose-700 mt-1 max-w-xs">{e.parse_error}</div>
                        )}
                      </td>
                      <td className="py-2 text-slate-500">{formatDate(e.created_at)}</td>
                      <td className="py-2 text-right">
                        {e.parse_status === "failed" && (
                          <Button
                            variant="secondary"
                            size="sm"
                            onClick={() => reparseMut.mutate(e.id)}
                            disabled={reparseMut.isPending}
                          >
                            <RotateCw className="h-3.5 w-3.5" />
                            Re-parse
                          </Button>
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
