"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { MessageSquare, FileText, BarChart2, CheckSquare, Zap } from "lucide-react";
import { cn } from "@/lib/utils";

const links = [
  { href: "/", label: "Chat", icon: MessageSquare },
  { href: "/documents", label: "Documents", icon: FileText },
  { href: "/analytics", label: "Analytics", icon: BarChart2 },
  { href: "/review", label: "Review", icon: CheckSquare },
];

export function Navigation() {
  const pathname = usePathname();
  return (
    <aside className="w-16 md:w-56 h-screen bg-card border-r flex flex-col py-4 shrink-0">
      <div className="flex items-center gap-2 px-4 mb-8">
        <Zap className="h-6 w-6 text-primary shrink-0" />
        <span className="hidden md:block font-bold text-lg truncate">OmniGraph AI</span>
      </div>
      <nav className="flex flex-col gap-1 px-2">
        {links.map(({ href, label, icon: Icon }) => (
          <Link
            key={href}
            href={href}
            className={cn(
              "flex items-center gap-3 rounded-md px-3 py-2 text-sm font-medium transition-colors",
              pathname === href
                ? "bg-primary text-primary-foreground"
                : "text-muted-foreground hover:bg-accent hover:text-accent-foreground"
            )}
          >
            <Icon className="h-4 w-4 shrink-0" />
            <span className="hidden md:block">{label}</span>
          </Link>
        ))}
      </nav>
      <div className="mt-auto px-4 hidden md:block">
        <p className="text-xs text-muted-foreground">v1.0.0 · Groq llama3-70b</p>
      </div>
    </aside>
  );
}
