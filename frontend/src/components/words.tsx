/** A title whose words rise into place one after another. It stays ordinary text for search and screen readers. */
export function Words({ children }: { children: string }) {
  return <>{children.split(" ").map((word, i) => <span key={i}>{i > 0 && " "}<span className="word" style={{ "--i": i } as React.CSSProperties}>{word}</span></span>)}</>;
}
