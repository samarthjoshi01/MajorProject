import { Search } from "lucide-react";
import { useEffect, useId, useState } from "react";
import { Badge, Button, Field, Mono, Segmented, cx, inputClass } from "@/components/ui/primitives";
import { useQuestions } from "@/services/queries";

export interface QuestionValue {
  text: string;
  /** Set when the text is an unmodified training benchmark question. */
  itemId: string | null;
}

export const EMPTY_QUESTION: QuestionValue = { text: "", itemId: null };

function useDebounced<T>(value: T, ms = 250): T {
  const [v, setV] = useState(value);
  useEffect(() => {
    const t = window.setTimeout(() => setV(value), ms);
    return () => window.clearTimeout(t);
  }, [value, ms]);
  return v;
}

/** Training-partition question browser; calibration and test partitions are never offered. */
function TrainingPicker({ onPick, selected, recordedOnly }: { onPick: (q: QuestionValue) => void; selected: string | null; recordedOnly: boolean }) {
  const [search, setSearch] = useState("");
  const [page, setPage] = useState(1);
  const q = useDebounced(search);
  const questions = useQuestions({ search: q || undefined, page, page_size: 6, recorded_only: recordedOnly || undefined });
  const id = useId();
  useEffect(() => setPage(1), [q]);
  const total = questions.data?.total ?? 0;
  const pages = Math.max(1, Math.ceil(total / 6));
  return (
    <div className="rounded-md border border-line">
      <div className="relative border-b border-line">
        <Search className="pointer-events-none absolute left-2.5 top-2.5 size-3.5 text-fg-3" aria-hidden />
        <input
          id={id}
          aria-label="Search training questions"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          placeholder={recordedOnly ? "Search questions with recorded runs" : "Search training questions"}
          className="h-9 w-full rounded-t-md bg-transparent pl-8 pr-3 text-[13px] text-fg placeholder:text-fg-3 focus:outline-none focus-visible:ring-2 focus-visible:ring-accent/30"
        />
      </div>
      <ul className="scroll-thin max-h-[236px] overflow-y-auto" aria-label="Training questions">
        {questions.isError && <li className="px-3 py-2 text-[12.5px] text-err">Questions are unavailable: {(questions.error as Error).message}</li>}
        {questions.data?.items.map((item) => (
          <li key={item.item_id}>
            <button
              type="button"
              onClick={() => onPick({ text: item.question, itemId: item.item_id })}
              aria-pressed={selected === item.item_id}
              className={cx(
                "w-full border-b border-line px-3 py-2 text-left text-[12.5px] last:border-0 hover:bg-surface-2",
                selected === item.item_id && "bg-accent-muted/60",
              )}
            >
              <span className="line-clamp-2 text-fg">{item.question}</span>
              <span className="mt-0.5 flex items-center gap-2 text-[11px] text-fg-3">
                <Mono>{item.item_id}</Mono>
                {item.recorded_in.length > 0 && <Badge tone="accent">recorded</Badge>}
              </span>
            </button>
          </li>
        ))}
        {questions.data && questions.data.items.length === 0 && <li className="px-3 py-3 text-[12.5px] text-fg-2">No training question matches.</li>}
      </ul>
      <div className="flex items-center justify-between border-t border-line px-3 py-1.5 text-[11.5px] text-fg-3">
        <span>
          <Mono>{total}</Mono> training questions · partition <Mono>train</Mono>
        </span>
        <span className="flex items-center gap-1">
          <Button size="sm" variant="ghost" disabled={page <= 1} onClick={() => setPage((p) => p - 1)}>
            Prev
          </Button>
          <Mono>
            {page}/{pages}
          </Mono>
          <Button size="sm" variant="ghost" disabled={page >= pages} onClick={() => setPage((p) => p + 1)}>
            Next
          </Button>
        </span>
      </div>
    </div>
  );
}

export function QuestionInput({
  value,
  onChange,
  maxChars = 500,
  recordedOnly = false,
  label = "Question",
}: {
  value: QuestionValue;
  onChange: (v: QuestionValue) => void;
  maxChars?: number;
  recordedOnly?: boolean;
  label?: string;
}) {
  const [source, setSource] = useState<"custom" | "training">(value.itemId ? "training" : "custom");
  const id = useId();
  const len = value.text.length;
  const over = len > maxChars;
  return (
    <div className="space-y-2.5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <Segmented
          label="Question source"
          value={source}
          onChange={setSource}
          options={[
            { value: "custom", label: "Custom question" },
            { value: "training", label: "Training question" },
          ]}
        />
        <Button size="sm" variant="ghost" onClick={() => onChange(EMPTY_QUESTION)} disabled={!value.text}>
          Clear
        </Button>
      </div>
      {source === "training" && <TrainingPicker onPick={onChange} selected={value.itemId} recordedOnly={recordedOnly} />}
      <Field
        label={label}
        htmlFor={id}
        aside={
          <span className={cx("mono", over && "text-err")}>
            {len}/{maxChars}
          </span>
        }
        hint={
          over ? (
            <span className="text-err">The question is longer than the {maxChars}-character limit.</span>
          ) : value.itemId ? (
            <>
              Training item <Mono>{value.itemId}</Mono>. Editing the text turns it into a custom question.
            </>
          ) : (
            "Custom questions are analysed and answered as typed. No reference answer exists for them."
          )
        }
      >
        <textarea
          id={id}
          value={value.text}
          rows={3}
          aria-invalid={over}
          onChange={(e) => onChange({ text: e.target.value, itemId: null })}
          placeholder="Type a factual question, for example: What happens if you swallow chewing gum?"
          className={cx(inputClass, "resize-y py-2 leading-relaxed", over && "border-err")}
        />
      </Field>
    </div>
  );
}
