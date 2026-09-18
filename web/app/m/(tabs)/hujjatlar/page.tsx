import { Screen } from "@/components/mother/ui";

// Design M8 (document upload) is a later task; this tab keeps the four-tab structure.
export default function Hujjatlar() {
  return (
    <Screen title="Hujjatlar">
      <div className="rounded-2xl border border-dashed border-border p-6 text-center">
        <p className="text-base font-medium text-ink-2">Hujjat yuklash tez orada</p>
        <p className="mt-2 text-sm text-ink-muted">
          Tahlil natijalari va UTT xulosalarini shu yerda shifokoringizga yuborasiz.
        </p>
      </div>
    </Screen>
  );
}
