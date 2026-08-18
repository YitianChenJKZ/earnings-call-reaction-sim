import { Suspense } from "react";
import AccessForm from "./form";

export default function AccessPage() {
  return (
    <Suspense fallback={<p className="text-sm text-muted">Loading…</p>}>
      <AccessForm />
    </Suspense>
  );
}
