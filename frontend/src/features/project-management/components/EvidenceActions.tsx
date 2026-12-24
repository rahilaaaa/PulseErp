import { useEffect, useState } from "react";
import FormDialog from "../../../shared/components/FormDialog";
import { getSubmissionFileBlob } from "../api";
import type { TaskCommentAttachment, TaskSubmissionAttachment } from "../types";

type PreviewKind = "image" | "pdf" | "video" | "text";

function previewKind(contentType: string): PreviewKind | null {
  if (["image/jpeg", "image/png", "image/webp"].includes(contentType)) return "image";
  if (contentType === "application/pdf") return "pdf";
  if (["video/mp4", "video/webm"].includes(contentType)) return "video";
  if (["text/plain", "text/csv"].includes(contentType)) return "text";
  return null;
}

export default function EvidenceActions({ file, onDownload, loadBlob = getSubmissionFileBlob }: { file: TaskSubmissionAttachment | TaskCommentAttachment; onDownload: (id: number, filename: string) => void; loadBlob?: (id: number) => Promise<Blob> }) {
  const [open, setOpen] = useState(false);
  const [preview, setPreview] = useState<{ url?: string; text?: string }>();
  const [error, setError] = useState("");
  const kind = previewKind(file.validated_content_type);

  useEffect(() => {
    if (!open || !kind) return;
    let active = true;
    let objectUrl: string | undefined;
    loadBlob(file.id).then(async (blob) => {
      if (!active) return;
      if (kind === "text") {
        const content = await blob.text();
        if (active) setPreview({ text: content });
      } else {
        objectUrl = URL.createObjectURL(blob);
        if (active) setPreview({ url: objectUrl });
      }
    }).catch(() => { if (active) setError("This file could not be opened. Check access and try again."); });
    return () => { active = false; if (objectUrl) URL.revokeObjectURL(objectUrl); setPreview(undefined); };
  }, [open, file.id, file.validated_content_type, kind, loadBlob]);

  if (!file.download_url) return null;
  return <>
    {kind && <button type="button" className="pm-link-button" onClick={() => { setError(""); setOpen(true); }}>View</button>}
    <button type="button" className="pm-link-button" onClick={() => onDownload(file.id, file.original_filename)}>Download</button>
    {open && kind && <FormDialog title={file.original_filename} className="pm-dialog pm-preview-dialog" onClose={() => setOpen(false)}>
        <button className="pm-secondary" type="button" onClick={()=>setOpen(false)}>Close</button>
        {error ? <p role="alert" className="pm-error">{error}</p> : !preview ? <p className="pm-state">Loading preview…</p> : kind === "image" ? <img className="pm-preview-image" src={preview.url} alt={file.original_filename} /> : kind === "video" ? <video className="pm-preview-media" src={preview.url} controls /> : kind === "pdf" ? <iframe className="pm-preview-pdf" src={preview.url} title={file.original_filename} /> : <pre className="pm-preview-text">{preview.text}</pre>}
      </FormDialog>}
  </>;
}
