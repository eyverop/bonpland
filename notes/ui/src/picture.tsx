import { useState } from "react";
import { fileUrl } from "./bridge";

/** A small copy of a picture, for the lists. */
export function Picture({ identifier, className }: { identifier: string; className: string }) {
  const [missing, setMissing] = useState(false);
  return <span className={`picture ${className}`}>{!missing && <img src={fileUrl(identifier, true)} alt="" loading="lazy" decoding="async" draggable={false} onError={() => setMissing(true)} />}</span>;
}
