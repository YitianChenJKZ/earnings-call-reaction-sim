import Link from "next/link";

export function Header() {
  return (
    <header className="border-b border-line">
      <div className="mx-auto flex max-w-6xl items-baseline justify-between px-6 py-4">
        <Link href="/" className="flex items-baseline gap-3 no-underline">
          <span className="font-mono text-[11px] tracking-ticker text-accent">REHEARSAL</span>
          <span className="hidden text-xs text-muted sm:inline">Earnings-call Q&amp;A engine</span>
        </Link>
        <nav className="flex items-baseline gap-6 text-xs">
          <Link href="/eval" className="text-muted hover:text-paper">
            Eval report
          </Link>
          <Link href="/access" className="text-muted hover:text-paper">
            Access
          </Link>
        </nav>
      </div>
    </header>
  );
}
