export type CaptionMode = "verbatim" | "condensed" | "overlay";
export type Cue = { start: number; end: number; text: string; textMode?: CaptionMode; words?: unknown[] };
export type CaptionReview = {
  reference: string;
  status: "review" | "matches-reference" | "unverified";
  findings: { kind: string; reference?: string[]; edited?: string[]; message?: string; reviewLevel?: string }[];
};

export function CaptionModeSelect({ mode, onChange }: {
  mode?: CaptionMode; onChange: (mode: CaptionMode) => void;
}) {
  return <select aria-label="Caption text mode" value={mode ?? "verbatim"}
    onChange={(event) => onChange(event.target.value as CaptionMode)}>
    <option value="verbatim">Verbatim dialogue</option>
    <option value="condensed">Condensed dialogue</option>
    <option value="overlay">Editorial overlay</option>
  </select>;
}

export function CaptionReviewNotice({ review }: { review?: CaptionReview | null }) {
  if (!review) return null;
  if (review.status==="unverified") return <p className="hint">Caption wording is unverified. Attach a reference subtitle track to compare it.</p>;
  if (review.status==="matches-reference") return <p className="hint">Dialogue matches the supplied subtitle track. Source accuracy still needs review.</p>;
  return <details open>
    <summary>Caption review · {review.findings.length} {review.findings.length===1 ? "finding" : "findings"}</summary>
    <p>Your caption edits are retained. {review.reference==="unavailable"
      ? "Review cue placement. No reference transcript is attached."
      : "Review the differences against the supplied reference."}</p>
    <ul>{review.findings.slice(0,12).map((finding,index) => <li key={index}>
      {finding.message || <>
        {finding.reviewLevel==="note" ? "Condensed dialogue · " : ""}
        {finding.kind.replaceAll("-"," ")}
        {finding.reference?.length ? ` · reference “${finding.reference.slice(0,16).join(" ")}”` : ""}
        {finding.edited?.length ? ` · edit “${finding.edited.slice(0,16).join(" ")}”` : ""}
      </>}
    </li>)}</ul>
    {review.findings.length>12 ? <p>{review.findings.length-12} more findings in the local review data.</p> : null}
  </details>;
}
