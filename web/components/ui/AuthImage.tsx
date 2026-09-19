"use client";

import { useEffect, useState } from "react";

import { cx } from "@/components/ui";

/** Loads an image through the authenticated API client and shows it via an object URL. */
export function AuthImage({
  load,
  alt,
  className,
  onOpen,
  fit = "cover",
}: {
  load: () => Promise<Blob>;
  alt: string;
  className?: string;
  onOpen?: (url: string) => void;
  /** "contain" shows the whole image (documents being read); "cover" crops to fill (thumbnails). */
  fit?: "cover" | "contain";
}) {
  const [url, setUrl] = useState<string | null>(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    let objectUrl: string | null = null;
    let cancelled = false;
    load()
      .then((b) => {
        if (cancelled) return;
        objectUrl = URL.createObjectURL(b);
        setUrl(objectUrl);
      })
      .catch(() => !cancelled && setFailed(true));
    return () => {
      cancelled = true;
      if (objectUrl) URL.revokeObjectURL(objectUrl);
    };
    // `load` is recreated each render by callers; the image identity is fixed per mount.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  if (failed) return <div className={cx("flex items-center justify-center bg-surface-2 text-xs text-ink-muted", className)}>—</div>;
  if (!url) return <div className={cx("animate-pulse bg-surface-2", className)} />;
  return (
    // eslint-disable-next-line @next/next/no-img-element -- object URL from an authenticated fetch
    <img
      src={url}
      alt={alt}
      className={cx(fit === "contain" ? "bg-white object-contain" : "object-cover", onOpen && "cursor-zoom-in", className)}
      onClick={onOpen ? () => onOpen(url) : undefined}
    />
  );
}
