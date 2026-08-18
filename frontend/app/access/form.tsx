"use client";

import { FormEvent, useState } from "react";
import { useSearchParams } from "next/navigation";

export default function AccessForm() {
  const params = useSearchParams();
  const invalid = params.get("invalid");
  const [code, setCode] = useState("");

  function onSubmit(e: FormEvent) {
    e.preventDefault();
    window.location.href = `/access?code=${encodeURIComponent(code.trim())}`;
  }

  return (
    <div className="max-w-lg">
      <p className="font-mono text-[11px] uppercase tracking-[0.18em] text-accent">Invite</p>
      <h1 className="mt-4 font-serif text-4xl italic">Access</h1>
      <p className="mt-4 text-sm leading-7 text-muted">
        Starting a simulation requires an invite code. Eval reports stay public — they cost
        nothing and they are the distribution asset.
      </p>
      {invalid ? (
        <p className="mt-6 text-sm text-accent" role="alert">
          That code is not on the list.
        </p>
      ) : null}
      <form onSubmit={onSubmit} className="mt-10 border-t border-line pt-6">
        <label className="block">
          <span className="font-mono text-[10px] uppercase tracking-[0.16em] text-muted">Code</span>
          <input
            value={code}
            onChange={(e) => setCode(e.target.value)}
            required
            autoComplete="off"
            className="mt-2 w-full bg-transparent font-mono text-sm tracking-ticker outline-none"
            placeholder="DEMO-2026"
          />
        </label>
        <button
          type="submit"
          className="mt-8 font-mono text-[11px] uppercase tracking-[0.16em] text-ink bg-accent px-5 py-3"
        >
          Continue
        </button>
      </form>
    </div>
  );
}
