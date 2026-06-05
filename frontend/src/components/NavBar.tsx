import { NavLink } from "react-router-dom";
import { cn } from "@/lib/utils";
import { Building2, Users, FileText, Workflow } from "lucide-react";

const items = [
  { to: "/clients", label: "Clients", icon: Building2 },
  { to: "/employees", label: "Employees", icon: Users },
  { to: "/templates", label: "Templates", icon: FileText },
  { to: "/batches", label: "Batches", icon: Workflow },
];

export function NavBar() {
  return (
    <header className="bg-white border-b border-slate-200">
      <div className="mx-auto max-w-6xl px-4 py-3 flex items-center gap-6">
        <h1 className="text-lg font-semibold text-slate-900">Resume Formatter</h1>
        <nav className="flex items-center gap-1">
          {items.map(({ to, label, icon: Icon }) => (
            <NavLink
              key={to}
              to={to}
              className={({ isActive }) =>
                cn(
                  "inline-flex items-center gap-2 rounded-md px-3 py-1.5 text-sm transition",
                  isActive
                    ? "bg-brand-100 text-brand-700"
                    : "text-slate-600 hover:bg-slate-100"
                )
              }
            >
              <Icon className="h-4 w-4" />
              {label}
            </NavLink>
          ))}
        </nav>
      </div>
    </header>
  );
}
