import { Link } from "react-router";
import { EmptyState } from "@/components/ui/primitives";

export default function NotFound() {
  return (
    <div className="pt-12">
      <EmptyState title="This page does not exist" action={<Link className="text-accent-fg underline underline-offset-4" to="/">Go to the overview</Link>}>
        The address may be mistyped, or the page belongs to a later phase.
      </EmptyState>
    </div>
  );
}
