"use client";
import "leaflet/dist/leaflet.css";
import clsx from "clsx";
import { ExternalLink, LocateFixed, MapPin, Navigation, Phone } from "lucide-react";
import type { LayerGroup, Map as LeafletMap } from "leaflet";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { useMutation } from "@tanstack/react-query";
import { Avatar } from "@/components/avatar";
import { Badge, Button, Empty, Field, Input, Loading, Notice, PageHead, Section, Select } from "@/components/ui";
import { api } from "@/lib/api";
import { words } from "@/lib/format";
import { put } from "@/lib/handoff";
import { useGet, useMe } from "@/lib/session";
import type { ProviderRow } from "@/lib/types";

interface Place { id: string; name: string; lat: number; lon: number; kind: string; address: string | null; phone: string | null; website: string | null; opening_hours: string | null; matches: boolean; distance_km: number }
interface Spot { name: string; lat: number; lon: number }

function MapView({ centre, places, picked, onPick }: { centre: Spot; places: Place[]; picked: string | null; onPick: (id: string) => void }) {
  const box = useRef<HTMLDivElement>(null), map = useRef<LeafletMap | null>(null), pins = useRef<LayerGroup | null>(null), pick = useRef(onPick), [ready, setReady] = useState(false);
  useEffect(() => { pick.current = onPick; });
  useEffect(() => {
    let off = false;
    import("leaflet").then(({ default: L }) => {
      if (off || !box.current) return;
      const m = map.current = L.map(box.current, { scrollWheelZoom: false }).setView([20, 0], 2);
      m.attributionControl.setPrefix(false);
      L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", { maxZoom: 19, attribution: '&copy; <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">OpenStreetMap</a> contributors' }).addTo(m);
      pins.current = L.layerGroup().addTo(m); setReady(true);
    });
    return () => { off = true; map.current?.remove(); map.current = null; setReady(false); };
  }, []);
  useEffect(() => {
    if (!ready) return;
    import("leaflet").then(({ default: L }) => {
      const m = map.current, layer = pins.current;
      if (!m || !layer) return;
      layer.clearLayers();
      L.marker([centre.lat, centre.lon], { icon: L.divIcon({ className: "", html: '<span class="map-here"></span>', iconSize: [18, 18] }), alt: "The place you searched", keyboard: false, interactive: false }).addTo(layer);
      places.forEach((p, i) => L.marker([p.lat, p.lon], { alt: p.name, title: p.name, zIndexOffset: p.matches ? 500 : 0, icon: L.divIcon({ className: "", iconSize: [28, 36], iconAnchor: [14, 34], html: `<span class="drop-in map-pin" data-match="${p.matches}" style="animation-delay:${Math.min(i, 25) * 30}ms"></span>` }) }).on("click", () => pick.current(p.id)).addTo(layer));
      const near = places.filter((p) => p.matches).slice(0, 8), shown = near.length > 2 ? near : places.slice(0, 15);
      m.fitBounds(L.latLngBounds([[centre.lat, centre.lon], ...shown.map((p) => [p.lat, p.lon] as [number, number])]).pad(0.15), { maxZoom: 15 });
    });
  }, [ready, centre, places]);
  useEffect(() => { const p = places.find((x) => x.id === picked); if (p && map.current) map.current.flyTo([p.lat, p.lon], Math.max(map.current.getZoom(), 15), { duration: 0.8, animate: !matchMedia("(prefers-reduced-motion: reduce)").matches }); }, [picked, places]);
  return <div ref={box} role="region" aria-label="Map of the results" className="isolate z-0 h-80 w-full rounded-[10px] border border-line lg:h-[36rem]" />;
}

export function Nearby() {
  const me = useMe(), asked = useSearchParams().get("specialty") ?? "", all = useGet<{ id: number; name: string }[]>("/directory/specialties");
  const [kind, setKind] = useState(/^\d+$/.test(asked) ? asked : ""), [radius, setRadius] = useState(5), [text, setText] = useState(""), [spot, setSpot] = useState<Spot | null>(null), [others, setOthers] = useState<Spot[]>([]), [problem, setProblem] = useState(""), [locating, setLocating] = useState(false), [picked, setPicked] = useState<string | null>(null);
  const here = useGet<ProviderRow[]>(kind ? `/directory/providers?specialty_id=${kind}` : null);
  // Only the newest search may fill the list; the position goes in the body, not in an address.
  const search = useMutation({ mutationFn: (s: { kind: string; spot: Spot; radius: number }) => api<Place[]>("/nearby/search", "POST", { specialty_id: +s.kind, lat: s.spot.lat, lon: s.spot.lon, radius_km: s.radius }) }), run = search.mutate;
  const locate = useMutation({ mutationFn: (q: string) => api<Spot[]>("/nearby/locate", "POST", { q }) });
  useEffect(() => { if (kind && spot) { setPicked(null); run({ kind, spot, radius }); } }, [kind, spot, radius, run]);
  useEffect(() => { if (picked) document.getElementById(`place-${picked}`)?.scrollIntoView({ block: "nearest" }); }, [picked]);

  function mine() {
    setProblem("");
    if (!navigator.geolocation) return setProblem("This browser cannot share a location. Type a place instead.");
    setLocating(true);
    navigator.geolocation.getCurrentPosition(
      (p) => { setLocating(false); setOthers([]); setSpot({ name: "your location", lat: p.coords.latitude, lon: p.coords.longitude }); },
      () => { setLocating(false); setProblem("Your location is not available. Allow it in the browser, or type a place instead."); }, { timeout: 12_000, maximumAge: 300_000 });
  }
  function find(e: React.FormEvent) {
    e.preventDefault(); setProblem("");
    locate.mutate(text.trim(), { onSuccess: (l) => { if (!l.length) return setProblem("No place with this name was found."); setSpot(l[0]); setOthers(l.slice(1)); }, onError: (x) => setProblem(x.message) });
  }
  const name = words(all.data?.find((s) => String(s.id) === kind)?.name), results = spot && kind ? search.data : undefined, matching = results?.filter((p) => p.matches).length ?? 0;
  return <>
    <PageHead title="Nearby doctors" lead="Doctors, clinics and hospitals around you, from OpenStreetMap." />
    <Section title="Where and what">
      <div className="grid items-end gap-4 md:grid-cols-[1fr_1.4fr_9rem]">
        <Field label="Specialty"><Select value={kind} onChange={(e) => setKind(e.target.value)}><option value="">Choose</option>{all.data?.map((s) => <option key={s.id} value={s.id}>{words(s.name)}</option>)}</Select></Field>
        <form onSubmit={find} className="flex items-end gap-2"><Field label="Town, area or postcode" className="grow"><Input type="search" required minLength={2} maxLength={120} value={text} onChange={(e) => setText(e.target.value)} /></Field><Button type="submit" variant="quiet" busy={locate.isPending}>Find</Button></form>
        <Field label="Within"><Select value={radius} onChange={(e) => setRadius(+e.target.value)}>{[2, 5, 10, 25].map((r) => <option key={r} value={r}>{r} km</option>)}</Select></Field></div>
      <div className="mt-4 flex flex-wrap items-center gap-3"><Button onClick={mine} busy={locating}>{!locating && <LocateFixed className="size-4" />}Use my location</Button><p className="max-w-[60ch] text-sm text-muted">OpenStreetMap receives the area you search, rounded to about 100 metres, and the map pictures you view. It does not receive your name or record.</p></div>
      {problem && <div className="mt-4"><Notice tone="danger">{problem}</Notice></div>}
      {others.length > 0 && <div className="mt-4 text-sm"><p className="text-muted">Another place with this name?</p><ul className="mt-1 flex flex-wrap gap-2">{others.map((o) => <li key={`${o.lat}${o.lon}`}><button className="press rounded-lg border border-line px-3 py-1.5 text-left hover:border-haem" onClick={() => { setOthers([...others.filter((x) => x !== o), spot!]); setSpot(o); }}>{o.name.split(", ").slice(0, 4).join(", ")}</button></li>)}</ul></div>}
    </Section>

    {kind && !!here.data?.length && <Section title={`${name}s you can book here`} className="mt-5"><ul className="grid gap-3 sm:grid-cols-2">{here.data.map((d) => <li key={d.provider_id} className="flex items-center gap-3 rounded-lg border border-line p-3"><Avatar name={d.name} /><div className="grow"><b>{d.name}</b><br /><span className="text-sm text-muted">{d.years_of_experience !== null && `${d.years_of_experience} years of experience`}</span></div>{me.role === "PATIENT" && <Link href={`/app/appointments?specialty=${kind}`} onClick={() => put("doctor", String(d.provider_id))} className="font-semibold text-haem underline">Book</Link>}</li>)}</ul></Section>}

    {spot && !kind && <div className="mt-5"><Notice tone="plain">Choose a specialty to see doctors around {spot.name.split(",")[0]}.</Notice></div>}
    {spot && kind && <div className="mt-5 grid items-start gap-5 lg:grid-cols-[1fr_1.3fr]">
      <div className="lg:order-2"><MapView centre={spot} places={results ?? NONE} picked={picked} onPick={setPicked} /></div>
      <Section title={`Around ${spot.name.split(",")[0]}`}>
        {search.isPending ? <div><p role="status" className="mb-3 text-muted">Searching the map</p><Loading /></div> : search.isError ? <Notice tone="danger" title={search.error.message}><Button small variant="quiet" className="mt-2" onClick={() => run({ kind, spot, radius })}>Try again</Button></Notice>
          : results && !results.length ? <Empty>Nothing is listed within {radius} km. Search a wider area.</Empty> : results && <>
            {!matching && <div className="mb-3"><Notice tone="plain">No place here names this specialty on OpenStreetMap. These clinics and hospitals may still have one: call first.</Notice></div>}
            <ul className="max-h-[32rem] space-y-2 overflow-y-auto pr-1">{results.map((p) => (
              <li key={p.id} id={`place-${p.id}`} className={clsx("rounded-lg border px-3.5 py-3 transition-colors", picked === p.id ? "border-haem bg-haem-soft/60" : "border-line")}>
                <div className="flex items-start justify-between gap-2"><button aria-pressed={picked === p.id} onClick={() => setPicked(p.id)} className="flex min-h-8 items-start gap-2 text-left font-semibold hover:text-haem"><MapPin className={clsx("mt-0.5 size-4 shrink-0", p.matches ? "text-eosin" : "text-muted")} aria-hidden />{p.name}</button><span className="shrink-0 text-sm tabular-nums text-muted">{p.distance_km} km</span></div>
                <p className="text-sm text-muted">{p.address ?? "Address not listed"}</p>{p.opening_hours && <p className="text-sm text-muted">Hours: {p.opening_hours}</p>}
                <div className="mt-2 flex flex-wrap items-center gap-x-4 gap-y-1 text-sm font-semibold">{p.matches ? <Badge tone="eosin">{name}</Badge> : <Badge>{p.kind === "hospital" ? "Hospital" : "Clinic"}, specialty not listed</Badge>}
                  <a href={`https://www.google.com/maps/dir/?api=1&destination=${p.lat},${p.lon}`} target="_blank" rel="noopener noreferrer" className="inline-flex min-h-8 items-center gap-1 text-haem underline"><Navigation className="size-3.5" aria-hidden />Directions</a>
                  {p.phone && <a href={`tel:${p.phone.split(";")[0].replace(/[^\d+]/g, "")}`} className="inline-flex min-h-8 items-center gap-1 text-haem underline"><Phone className="size-3.5" aria-hidden />{p.phone.split(";")[0]}</a>}
                  {p.website && <a href={p.website} target="_blank" rel="noopener noreferrer" className="inline-flex min-h-8 items-center gap-1 text-haem underline"><ExternalLink className="size-3.5" aria-hidden />Website</a>}</div></li>))}</ul>
            <p className="mt-3 text-sm text-muted">Anyone can edit OpenStreetMap, and Meridian has not checked these places. Directions open in Google Maps.</p></>}
      </Section></div>}
  </>;
}
const NONE: Place[] = [];
