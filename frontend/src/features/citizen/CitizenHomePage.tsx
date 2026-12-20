import { useEffect, useState } from "react";
import {
  Camera,
  CheckCircle2,
  Copy,
  Info,
  Lamp,
  Droplets,
  Trash2,
  Construction,
  HelpCircle,
  ArrowRight,
  AlertCircle,
} from "lucide-react";
import { Link } from "react-router-dom";
import { api, ApiError } from "../../api/client";
import type { IssueCategory, NearbySummary, ReportCreateResponse } from "../../api/types";
import { LocationPicker } from "../map/LocationPicker";

const CATEGORY_OPTIONS: Array<{
  id: IssueCategory;
  title: string;
  desc: string;
  icon: React.ComponentType<{ className?: string }>;
}> = [
  { id: "pothole", title: "Pothole / Road", desc: "Cracks, craters, road hazard", icon: Construction },
  { id: "garbage", title: "Garbage / Bin", desc: "Overflowing bin or dumping", icon: Trash2 },
  { id: "streetlight", title: "Streetlight", desc: "Dark pole or flickering light", icon: Lamp },
  { id: "water_leak", title: "Water Leak", desc: "Pipe leak or blocked drain", icon: Droplets },
  { id: "other", title: "Other / Unsure", desc: "Let staff triage for you", icon: HelpCircle },
];

// Default map center: Hyderabad (illustrative proposal scenario, Slide 4)
const DEFAULT_LAT = 17.4435;
const DEFAULT_LON = 78.3772;

export function CitizenHomePage() {
  const [category, setCategory] = useState<IssueCategory>("pothole");
  const [description, setDescription] = useState("");
  const [locationLabel, setLocationLabel] = useState("");
  const [latitude, setLatitude] = useState(DEFAULT_LAT);
  const [longitude, setLongitude] = useState(DEFAULT_LON);
  const [accuracy, setAccuracy] = useState<number | null>(null);
  const [photo, setPhoto] = useState<File | null>(null);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [consent, setConsent] = useState(false);

  const [nearby, setNearby] = useState<NearbySummary | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [receipt, setReceipt] = useState<ReportCreateResponse | null>(null);
  const [copied, setCopied] = useState(false);

  // Privacy-safe nearby open issue count hint whenever pin changes
  useEffect(() => {
    const timer = setTimeout(() => {
      api
        .nearbySummary(latitude, longitude, 50)
        .then(setNearby)
        .catch(() => setNearby(null));
    }, 350);
    return () => clearTimeout(timer);
  }, [latitude, longitude]);

  useEffect(() => {
    return () => {
      if (previewUrl) URL.revokeObjectURL(previewUrl);
    };
  }, [previewUrl]);

  const handlePhotoChange = (file: File | null) => {
    setError(null);
    if (!file) {
      setPhoto(null);
      setPreviewUrl(null);
      return;
    }
    if (!["image/jpeg", "image/png"].includes(file.type)) {
      setError("Please choose a JPEG or PNG photo (HEIC/WebP not accepted in MVP).");
      return;
    }
    if (file.size > 5 * 1024 * 1024) {
      setError("Photo is larger than 5 MB. Please select a smaller image.");
      return;
    }
    setPhoto(file);
    setPreviewUrl(URL.createObjectURL(file));
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    if (!photo) {
      setError("Please attach a clear photo of the issue.");
      return;
    }
    if (!consent) {
      setError("Please confirm the privacy & non-emergency disclaimer.");
      return;
    }

    setSubmitting(true);
    try {
      const form = new FormData();
      form.append("photo", photo);
      form.append("category", category);
      form.append("description", description.trim());
      form.append("latitude", String(latitude));
      form.append("longitude", String(longitude));
      if (accuracy !== null) form.append("location_accuracy_m", String(accuracy));
      form.append("location_label", locationLabel.trim());
      form.append("consent_accepted", String(consent));

      // Idempotency key prevents duplicate tickets on mobile network retries
      const idempotencyKey = crypto.randomUUID();
      const res = await api.createReport(form, idempotencyKey);
      setReceipt(res);

      // Save latest tracking reference locally for convenience (user still gets copyable link)
      try {
        localStorage.setItem(
          `civicsense_track_${res.ticket_code}`,
          res.tracking_token
        );
      } catch {
        // Ignore storage errors in private mode
      }
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not submit report. Please try again.");
    } finally {
      setSubmitting(false);
    }
  };

  if (receipt) {
    const shareUrl = `${window.location.origin}${receipt.tracking_path}`;
    return (
      <div className="mx-auto max-w-xl rounded-2xl border border-emerald-200 bg-white p-6 shadow-sm">
        <div className="flex items-start gap-3">
          <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-emerald-100 text-emerald-700">
            <CheckCircle2 className="h-6 w-6" />
          </div>
          <div>
            <h1 className="text-xl font-bold text-slatecore-900">Report Submitted</h1>
            <p className="mt-1 text-sm text-slate-600">{receipt.message}</p>
          </div>
        </div>

        <div className="mt-5 space-y-3 rounded-xl border border-slate-200 bg-slate-50 p-4 text-sm">
          <div className="flex justify-between">
            <span className="text-slate-500">Ticket ID</span>
            <span className="font-mono font-bold text-slatecore-900">{receipt.ticket_code}</span>
          </div>
          <div className="flex justify-between">
            <span className="text-slate-500">Initial Department</span>
            <span className="font-medium text-slate-800">
              {receipt.department?.name ?? "General Triage Queue"}
            </span>
          </div>
          <div className="flex justify-between">
            <span className="text-slate-500">Status</span>
            <span className="font-medium capitalize text-civic-700">{receipt.status}</span>
          </div>
        </div>

        <div className="mt-4 rounded-xl border border-amber-200 bg-amber-50 p-3 text-xs text-amber-900">
          <strong className="block">Save your private tracking link:</strong>
          <div className="mt-2 flex items-center gap-2">
            <input
              readOnly
              value={shareUrl}
              className="w-full rounded-lg border border-amber-200 bg-white px-2.5 py-1.5 font-mono text-[11px] text-slate-700"
            />
            <button
              type="button"
              onClick={() => {
                navigator.clipboard?.writeText(shareUrl);
                setCopied(true);
                setTimeout(() => setCopied(false), 2000);
              }}
              className="inline-flex shrink-0 items-center gap-1 rounded-lg bg-amber-700 px-3 py-1.5 text-xs font-semibold text-white hover:bg-amber-800"
            >
              <Copy className="h-3.5 w-3.5" />
              {copied ? "Copied!" : "Copy"}
            </button>
          </div>
        </div>

        <div className="mt-6 flex flex-wrap gap-3">
          <Link
            to={receipt.tracking_path}
            className="inline-flex flex-1 items-center justify-center gap-2 rounded-xl bg-civic-600 px-4 py-2.5 text-sm font-semibold text-white transition hover:bg-civic-700"
          >
            Track This Ticket
            <ArrowRight className="h-4 w-4" />
          </Link>
          <button
            type="button"
            onClick={() => {
              setReceipt(null);
              setPhoto(null);
              setPreviewUrl(null);
              setDescription("");
              setLocationLabel("");
              setConsent(false);
            }}
            className="rounded-xl border border-slate-300 bg-white px-4 py-2.5 text-sm font-medium text-slate-700 hover:bg-slate-50"
          >
            Submit Another
          </button>
        </div>
      </div>
    );
  }

  return (
    <div className="grid gap-6 lg:grid-cols-[1fr_360px]">
      <form
        onSubmit={handleSubmit}
        className="space-y-6 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm sm:p-6"
      >
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slatecore-900">
            Report a Local Civic Issue
          </h1>
          <p className="mt-1 text-sm text-slate-600">
            Takes under a minute. You do not need to know which municipal department handles it.
          </p>
        </div>

        {/* 1. Category */}
        <section className="space-y-2.5">
          <label className="block text-sm font-semibold text-slate-800">
            1. What type of issue is this?
          </label>
          <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-3">
            {CATEGORY_OPTIONS.map((opt) => {
              const Icon = opt.icon;
              const selected = category === opt.id;
              return (
                <button
                  key={opt.id}
                  type="button"
                  onClick={() => setCategory(opt.id)}
                  className={`flex flex-col items-start rounded-xl border p-3 text-left transition ${
                    selected
                      ? "border-civic-500 bg-civic-50 ring-1 ring-civic-500"
                      : "border-slate-200 bg-white hover:border-slate-300 hover:bg-slate-50"
                  }`}
                >
                  <Icon className={`h-5 w-5 ${selected ? "text-civic-700" : "text-slate-500"}`} />
                  <span className="mt-2 text-xs font-semibold text-slate-900">{opt.title}</span>
                  <span className="mt-0.5 text-[11px] text-slate-500">{opt.desc}</span>
                </button>
              );
            })}
          </div>
        </section>

        {/* 2. Photo Upload */}
        <section className="space-y-2.5">
          <label className="block text-sm font-semibold text-slate-800">
            2. Upload a clear photo (JPEG / PNG, max 5 MB)
          </label>
          <label className="flex cursor-pointer flex-col items-center justify-center rounded-xl border-2 border-dashed border-slate-300 bg-slate-50 p-4 text-center transition hover:border-civic-500 hover:bg-civic-50/40">
            {previewUrl ? (
              <img
                src={previewUrl}
                alt="Issue preview"
                className="max-h-56 rounded-lg object-contain shadow-sm"
              />
            ) : (
              <>
                <Camera className="h-8 w-8 text-civic-600" />
                <span className="mt-2 text-sm font-medium text-slate-700">
                  Tap to take or select a photo
                </span>
                <span className="mt-0.5 text-xs text-slate-500">
                  EXIF location & camera metadata are stripped automatically for privacy
                </span>
              </>
            )}
            <input
              type="file"
              accept="image/jpeg,image/png"
              capture="environment"
              className="hidden"
              onChange={(e) => handlePhotoChange(e.target.files?.[0] ?? null)}
            />
          </label>
        </section>

        {/* 3. Location Picker */}
        <section className="space-y-2.5">
          <label className="block text-sm font-semibold text-slate-800">
            3. Confirm the exact location
          </label>
          <LocationPicker
            latitude={latitude}
            longitude={longitude}
            accuracy={accuracy}
            onChange={(lat, lon, acc) => {
              setLatitude(lat);
              setLongitude(lon);
              setAccuracy(acc);
            }}
          />
          {nearby && nearby.open_count > 0 && (
            <div className="flex items-start gap-2 rounded-lg border border-sky-200 bg-sky-50 px-3 py-2 text-xs text-sky-900">
              <Info className="mt-0.5 h-3.5 w-3.5 shrink-0 text-sky-600" />
              <span>{nearby.message}</span>
            </div>
          )}
          <input
            type="text"
            value={locationLabel}
            onChange={(e) => setLocationLabel(e.target.value)}
            maxLength={200}
            placeholder="Nearby landmark or road name (optional, e.g., Outside Main Gate)"
            className="w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm outline-none focus:border-civic-500 focus:ring-2 focus:ring-civic-500/20"
          />
        </section>

        {/* 4. Description */}
        <section className="space-y-2">
          <label className="block text-sm font-semibold text-slate-800">
            4. Short description (optional)
          </label>
          <textarea
            rows={3}
            value={description}
            onChange={(e) => setDescription(e.target.value)}
            maxLength={1500}
            placeholder="Describe size, hazard, or how long the issue has been there..."
            className="w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm outline-none focus:border-civic-500 focus:ring-2 focus:ring-civic-500/20"
          />
        </section>

        {/* 5. Consent */}
        <label className="flex items-start gap-2.5 rounded-xl border border-slate-200 bg-slate-50 p-3 text-xs text-slate-700">
          <input
            type="checkbox"
            checked={consent}
            onChange={(e) => setConsent(e.target.checked)}
            className="mt-0.5 h-4 w-4 rounded border-slate-300 accent-civic-600"
          />
          <span>
            I confirm this photo contains no private emergency details and understand CivicSense is
            a simulated triage demo (no live municipal dispatch). My photo is stored privately and
            EXIF metadata is removed.
          </span>
        </label>

        {error && (
          <div className="flex items-center gap-2 rounded-xl border border-rose-200 bg-rose-50 px-3.5 py-2.5 text-sm text-rose-800">
            <AlertCircle className="h-4 w-4 shrink-0" />
            <span>{error}</span>
          </div>
        )}

        <button
          type="submit"
          disabled={submitting}
          className="flex w-full items-center justify-center gap-2 rounded-xl bg-civic-600 px-5 py-3 text-sm font-semibold text-white shadow-sm transition hover:bg-civic-700 disabled:opacity-60"
        >
          {submitting ? "Submitting report..." : "Submit Report"}
          <ArrowRight className="h-4 w-4" />
        </button>
      </form>

      {/* Side Info Panel */}
      <aside className="space-y-4">
        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
          <h2 className="text-sm font-bold text-slatecore-900">How CivicSense Works</h2>
          <ol className="mt-3 space-y-3 text-xs text-slate-600">
            <li className="flex gap-2.5">
              <span className="flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-civic-100 font-bold text-civic-700">
                1
              </span>
              <span>Upload a photo and confirm the exact pin on the map.</span>
            </li>
            <li className="flex gap-2.5">
              <span className="flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-civic-100 font-bold text-civic-700">
                2
              </span>
              <span>
                You receive a ticket ID & private tracking link immediately — AI analysis never
                blocks submission.
              </span>
            </li>
            <li className="flex gap-2.5">
              <span className="flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-civic-100 font-bold text-civic-700">
                3
              </span>
              <span>
                Automated triage suggests road-damage detections, checks nearby duplicates, and
                flags low-confidence items for human review.
              </span>
            </li>
            <li className="flex gap-2.5">
              <span className="flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-civic-100 font-bold text-civic-700">
                4
              </span>
              <span>
                Simulated municipal staff verify evidence, assign the right department, and update
                the status timeline.
              </span>
            </li>
          </ol>
        </div>

        <div className="rounded-2xl border border-dashed border-slate-300 bg-white p-5 text-xs text-slate-600">
          <h3 className="font-semibold text-slate-800">Already submitted a report?</h3>
          <p className="mt-1">
            Open your saved tracking link or enter your Ticket ID + token to view live status
            updates.
          </p>
          <Link
            to="/track"
            className="mt-3 inline-flex items-center gap-1 font-semibold text-civic-700 hover:underline"
          >
            Go to Ticket Tracker <ArrowRight className="h-3.5 w-3.5" />
          </Link>
        </div>
      </aside>
    </div>
  );
}
