import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Plus } from "lucide-react";
import { createClient, listClients } from "@/api/clients";
import { extractApiError } from "@/api/client";
import { Button } from "@/components/ui/Button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/Card";
import { Input, Label, TextArea } from "@/components/ui/Input";
import { useToast } from "@/components/Toast";
import { formatDate } from "@/lib/utils";

export function ClientsPage() {
  const qc = useQueryClient();
  const toast = useToast();
  const [name, setName] = useState("");
  const [pattern, setPattern] = useState("{FirstName}{LastName}_{ClientName}_{YYYYMMDD}");
  const [notes, setNotes] = useState("");

  const { data: clients, isLoading } = useQuery({
    queryKey: ["clients"],
    queryFn: listClients,
  });

  const createMut = useMutation({
    mutationFn: createClient,
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["clients"] });
      setName("");
      setNotes("");
      toast.push("success", "Client created.");
    },
    onError: (err) => toast.push("error", extractApiError(err)),
  });

  return (
    <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
      <div className="lg:col-span-1">
        <Card>
          <CardHeader>
            <CardTitle>New client</CardTitle>
          </CardHeader>
          <CardContent>
            <form
              onSubmit={(e) => {
                e.preventDefault();
                if (!name.trim()) return;
                createMut.mutate({
                  name: name.trim(),
                  default_filename_pattern: pattern,
                  notes: notes.trim() || null,
                });
              }}
              className="flex flex-col gap-3"
            >
              <div>
                <Label htmlFor="client-name">Name</Label>
                <Input
                  id="client-name"
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  placeholder="Acme Corp"
                  required
                />
              </div>
              <div>
                <Label htmlFor="client-pattern">Default filename pattern</Label>
                <Input
                  id="client-pattern"
                  value={pattern}
                  onChange={(e) => setPattern(e.target.value)}
                />
                <p className="text-xs text-slate-500 mt-1">
                  Tokens: <code>{`{FirstName}`}</code> <code>{`{LastName}`}</code>{" "}
                  <code>{`{ClientName}`}</code> <code>{`{YYYYMMDD}`}</code>
                </p>
              </div>
              <div>
                <Label htmlFor="client-notes">Notes</Label>
                <TextArea
                  id="client-notes"
                  value={notes}
                  onChange={(e) => setNotes(e.target.value)}
                />
              </div>
              <Button type="submit" disabled={createMut.isPending}>
                <Plus className="h-4 w-4" />
                {createMut.isPending ? "Creating..." : "Create client"}
              </Button>
            </form>
          </CardContent>
        </Card>
      </div>

      <div className="lg:col-span-2">
        <Card>
          <CardHeader>
            <CardTitle>Clients</CardTitle>
          </CardHeader>
          <CardContent>
            {isLoading ? (
              <p className="text-sm text-slate-500">Loading…</p>
            ) : !clients || clients.length === 0 ? (
              <p className="text-sm text-slate-500">No clients yet.</p>
            ) : (
              <table className="w-full text-sm">
                <thead className="text-left text-slate-500">
                  <tr>
                    <th className="font-medium py-2">Name</th>
                    <th className="font-medium py-2">Filename pattern</th>
                    <th className="font-medium py-2">Created</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {clients.map((c) => (
                    <tr key={c.id}>
                      <td className="py-2 font-medium">{c.name}</td>
                      <td className="py-2 text-slate-600 font-mono text-xs">
                        {c.default_filename_pattern}
                      </td>
                      <td className="py-2 text-slate-500">{formatDate(c.created_at)}</td>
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
