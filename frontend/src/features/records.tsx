"use client";
import clsx from "clsx";
import { Download, FileText, LoaderCircle, RefreshCw, Search, Trash2, Upload } from "lucide-react";
import { useRef, useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { Badge, Button, Empty, Field, Input, Load, Modal, Notice, Pager, Section, Select, toneOf } from "@/components/ui";
import { useToast } from "@/components/toast";
import { api, download, upload } from "@/lib/api";
import { day, isoDay, moment, size, words } from "@/lib/format";
import { renew, useAction, useCan, useGet } from "@/lib/session";
import type { Doc, DocDetail, Paged } from "@/lib/types";

const TYPES = ["LAB_REPORT", "PRESCRIPTION", "DIAGNOSTIC_REPORT", "DISCHARGE_SUMMARY", "INSURANCE", "OTHER"];
const ACCEPT = ".pdf,.docx,.png,.jpg,.jpeg,.tif,.tiff,.bmp";
const working = (d?: Doc | null) => ["QUEUED", "RUNNING"].includes(d?.processing?.status ?? "");

function State({ doc }: { doc: Doc }) {
  const status = doc.processing?.status;
  if (!status || status === "SUCCEEDED") return <Badge tone="ok">Read</Badge>;
  if (status === "FAILED") return <Badge tone="danger">Could not be read</Badge>;
  return <Badge tone="warn"><LoaderCircle className="size-3.5 animate-spin" aria-hidden />Reading</Badge>;
}

function UploadForm({ patientId, onClose }: { patientId: number; onClose: () => void }) {
  const [file, setFile] = useState<File | null>(null), [over, setOver] = useState(false), [progress, setProgress] = useState<number | null>(null), [error, setError] = useState("");
  const picker = useRef<HTMLInputElement>(null), queries = useQueryClient(), toast = useToast();
  async function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!file) return setError("Choose a file first.");
    const form = new FormData(event.currentTarget);
    for (const [k, v] of [...form]) if (v === "") form.delete(k);
    form.set("file", file);
    setProgress(0); setError("");
    try {
      await upload(`/patients/${patientId}/documents`, form, setProgress);
      renew(queries); toast("Uploaded. Meridian is reading it now."); onClose();
    } catch (e) { setError((e as Error).message); setProgress(null); }
  }
  return (
    <Modal open onClose={onClose} title="Upload a document" description="PDF, Word, or a photo or scan. Up to 25 MB.">
      <form onSubmit={submit} className="space-y-4">
        {error && <Notice tone="danger">{error}</Notice>}
        <button type="button" onClick={() => picker.current?.click()} onDragOver={(e) => { e.preventDefault(); setOver(true); }} onDragLeave={() => setOver(false)} onDrop={(e) => { e.preventDefault(); setOver(false); setFile(e.dataTransfer.files[0] ?? null); }}
          className={clsx("flex w-full flex-col items-center gap-2 rounded-xl border-2 border-dashed px-4 py-8 transition-colors", over ? "border-eosin bg-eosin-soft" : "border-haem/40 hover:border-haem")}>
          <Upload className="size-6 text-haem" />{file ? <span className="break-all font-semibold">{file.name}, {size(file.size)}</span> : <span>Drop a file here, or <b className="text-haem underline">choose one</b></span>}
        </button>
        <input ref={picker} type="file" accept={ACCEPT} className="sr-only" tabIndex={-1} aria-label="File" onChange={(e) => setFile(e.target.files?.[0] ?? null)} />
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label="Type"><Select name="type">{TYPES.map((t) => <option key={t} value={t}>{words(t)}</option>)}</Select></Field>
          <Field label="Date on the document (optional)"><Input type="date" name="document_date" max={isoDay()} /></Field>
        </div>
        <Field label="Note (optional)"><Input name="description" maxLength={1000} /></Field>
        {progress !== null && <div role="progressbar" aria-valuenow={Math.round(progress * 100)} aria-label="Upload" className="h-2 overflow-hidden rounded bg-line"><div className="h-full bg-action transition-[width]" style={{ width: `${progress * 100}%` }} /></div>}
        <Button type="submit" busy={progress !== null}>Upload</Button>
      </form>
    </Modal>
  );
}

function Detail({ patientId, id, onClose }: { patientId: number; id: number; onClose: () => void }) {
  const base = `/patients/${patientId}/documents/${id}`, can = useCan();
  const query = useGet<DocDetail>(base, { refetchInterval: (d) => (working(d) ? 2000 : false) });
  const [sure, setSure] = useState(false);
  const save = useAction((name: string) => download(`${base}/file`, name));
  const again = useAction(() => api(`${base}/reprocess`, "POST"), "Reading the document again");
  const remove = useAction(() => api(base, "DELETE"), "Document deleted");
  return (
    <Modal open wide onClose={onClose} title={query.data?.file_name ?? "Document"}>
      <Load query={query}>{(doc) => (
        <div className="space-y-5">
          <div className="flex flex-wrap items-center gap-2"><State doc={doc} /><span className="text-muted">{words(doc.type)}, {size(doc.size)}, uploaded {moment(doc.uploaded_at)} by {doc.uploaded_by}</span></div>
          {doc.processing?.error && <Notice tone="danger" title="This document could not be read.">The original file is safe. Try a clearer scan, or read it again.</Notice>}
          <div className="flex flex-wrap gap-2">
            <Button small busy={save.isPending} onClick={() => save.mutate(doc.file_name)}><Download className="size-4" />Download original</Button>
            {can("records.write") && <Button small variant="quiet" disabled={working(doc)} busy={again.isPending} onClick={() => again.mutate()}><RefreshCw className="size-4" />Read again</Button>}
            {can("records.delete") && (sure ? <Button small variant="danger" busy={remove.isPending} onClick={() => remove.mutate(undefined, { onSuccess: onClose })}>Yes, delete this document</Button> : <Button small variant="danger" onClick={() => setSure(true)}><Trash2 className="size-4" />Delete</Button>)}
          </div>
          {sure && <p className="text-sm text-muted">It disappears from every screen at once. The encrypted file is kept until your retention period ends.</p>}
          <div><h3 className="mb-2 text-lg">Values found</h3>
            {doc.extracted.length ? <ul className="space-y-2">{doc.extracted.map((x) => (
              <li key={`${x.category}${x.index}`} className={clsx("rounded-lg px-3.5 py-2.5", x.status === "VERIFIED" ? "verified" : "unverified", x.status === "REJECTED" && "opacity-60")}>
                <div className="flex flex-wrap justify-between gap-2"><p><b>{x.name}</b> {[x.values.value, x.values.unit, x.values.dosage, x.values.frequency].filter(Boolean).join(" ")}</p><Badge tone={toneOf(x.status)}>{x.status === "UNREVIEWED" ? "Not verified" : words(x.status)}</Badge></div>
                <p className="text-sm text-muted">Source line: “{x.quote}”. {words(x.confidence.level)} confidence.</p></li>))}</ul>
              : <p className="text-muted">{working(doc) ? "Still reading." : "No structured values were found."}</p>}</div>
          {doc.text.length > 0 && <details><summary className="font-semibold text-haem">Full text</summary><div className="mt-3 max-h-96 space-y-4 overflow-y-auto rounded-lg bg-glass p-4">{doc.text.map((t, i) => <div key={i}>{t.page_start && <p className="text-sm font-semibold text-muted">Page {t.page_start}{t.section && `, ${t.section}`}</p>}<p className="whitespace-pre-wrap">{t.text}</p></div>)}</div></details>}
          {doc.versions.length > 0 && <p className="text-sm text-muted">Earlier versions kept: {doc.versions.map((v) => `${v.version} (${day(v.modified_at)})`).join(", ")}</p>}
        </div>)}</Load>
    </Modal>
  );
}

export function Records({ patientId }: { patientId: number }) {
  const can = useCan();
  const [search, setSearch] = useState(""), [q, setQ] = useState(""), [type, setType] = useState(""), [sort, setSort] = useState("-uploaded_at"), [offset, setOffset] = useState(0);
  const [adding, setAdding] = useState(false), [open, setOpen] = useState<number | null>(null);
  const params = new URLSearchParams({ limit: "15", offset: String(offset), sort, ...(q && { q }), ...(type && { type }) });
  const query = useGet<Paged<Doc>>(`/patients/${patientId}/documents?${params}`, { refetchInterval: (page) => (page?.items.some(working) ? 2500 : false) });
  return (
    <Section title="Documents" action={can("records.write") && <Button onClick={() => setAdding(true)}><Upload className="size-4" />Upload document</Button>}>
      <form className="mb-4 grid items-end gap-3 sm:grid-cols-[1fr_auto_auto_auto]" onSubmit={(e) => { e.preventDefault(); setQ(search.trim()); setOffset(0); }}>
        <Field label="Search names and contents"><Input type="search" value={search} onChange={(e) => { setSearch(e.target.value); if (!e.target.value) setQ(""); }} /></Field>
        <Field label="Type"><Select value={type} onChange={(e) => { setType(e.target.value); setOffset(0); }}><option value="">All types</option>{TYPES.map((t) => <option key={t} value={t}>{words(t)}</option>)}</Select></Field>
        <Field label="Order"><Select value={sort} onChange={(e) => setSort(e.target.value)}><option value="-uploaded_at">Newest first</option><option value="uploaded_at">Oldest first</option><option value="file_name">Name</option></Select></Field>
        <Button type="submit" variant="quiet"><Search className="size-4" />Search</Button>
      </form>
      <Load query={query}>{(page) => page.items.length ? <><ul className="divide-y divide-line">{page.items.map((d) => (
        <li key={d.document_id}><button onClick={() => setOpen(d.document_id)} className="flex w-full flex-wrap items-center gap-x-4 gap-y-1 rounded-lg px-2 py-3 text-left hover:bg-glass"><FileText className="size-6 shrink-0 text-haem" /><span className="min-w-0 grow basis-52"><span className="block truncate font-semibold">{d.file_name}</span><span className="text-sm text-muted">{words(d.type)}, {day(d.document_date ?? d.uploaded_at)}{d.description && `. ${d.description}`}</span></span><State doc={d} /></button></li>))}</ul><Pager page={page} onChange={setOffset} /></>
        : <Empty>{q || type ? "No document matches. Try other words or another type." : "No documents yet. Upload a report, prescription or scan to begin."}</Empty>}</Load>
      {adding && <UploadForm patientId={patientId} onClose={() => setAdding(false)} />}
      {open && <Detail patientId={patientId} id={open} onClose={() => setOpen(null)} />}
    </Section>
  );
}
