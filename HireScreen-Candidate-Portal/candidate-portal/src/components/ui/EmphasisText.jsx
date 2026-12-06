/** Renders text where **double-starred** parts are shown in the darker "emphasis" colour. */
export default function EmphasisText({ text }) {
  return (
    <>
      {String(text)
        .split(/\*\*(.+?)\*\*/g)
        .map((part, i) =>
          i % 2 === 1 ? (
            <span key={i} className="text-on-surface">
              {part}
            </span>
          ) : (
            part
          )
        )}
    </>
  );
}
