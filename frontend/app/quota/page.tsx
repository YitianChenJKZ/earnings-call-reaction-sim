import Link from "next/link";

export default function QuotaPage({
  searchParams,
}: {
  searchParams: { code?: string; msg?: string };
}) {
  const code = searchParams.code || "quota";
  const msg = searchParams.msg || "This run was refused by a quota, not a server error.";
  const title =
    code === "invite_required"
      ? "Invite required"
      : code === "invite_invalid"
        ? "Unknown invite"
        : code === "daily_cap"
          ? "Daily cap reached"
          : code === "monthly_budget"
            ? "Monthly budget exhausted"
            : "Run refused";

  return (
    <div className="max-w-xl">
      <p className="font-mono text-[11px] uppercase tracking-[0.18em] text-accent">Not a 500</p>
      <h1 className="mt-4 font-serif text-5xl italic">{title}</h1>
      <p className="mt-6 text-sm leading-7 text-muted">{msg}</p>
      <div className="mt-10 flex gap-6 border-t border-line pt-6 text-sm">
        <Link href="/access" className="text-accent">
          Enter a code
        </Link>
        <Link href="/eval/ACME/2026-07-29" className="text-muted">
          Read the public eval
        </Link>
      </div>
    </div>
  );
}
