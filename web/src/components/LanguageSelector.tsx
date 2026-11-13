/**
 * Sélection de la paire de langues, du moteur de traduction
 * et du format de sortie avant de lancer une traduction.
 */

import { useEffect, useState } from "react";
import { listLanguages } from "../api/client";
import type { EngineName, LanguagePair, OutputFormat } from "../api/types";
import { Button } from "./ui/Button";

export interface TranslationChoice {
  pair: LanguagePair;
  engine: EngineName;
  outputFormat: OutputFormat;
}

interface LanguageSelectorProps {
  onLaunch: (choice: TranslationChoice) => void;
  busy: boolean;
}

export function LanguageSelector({ onLaunch, busy }: LanguageSelectorProps) {
  const [pairs, setPairs] = useState<LanguagePair[]>([]);
  const [pairId, setPairId] = useState<string>("");
  const [engine, setEngine] = useState<EngineName>("helsinki");
  const [outputFormat, setOutputFormat] = useState<OutputFormat>("cbz");
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    listLanguages()
      .then((data) => {
        setPairs(data);
        if (data.length > 0) setPairId(data[0].id);
      })
      .catch((err: unknown) =>
        setError(err instanceof Error ? err.message : "Impossible de charger les langues."),
      );
  }, []);

  const selected = pairs.find((p) => p.id === pairId) ?? null;

  return (
    <div className="flex flex-wrap items-end gap-4">
      <label className="flex flex-col gap-1.5 text-xs font-medium text-[var(--color-text-faint)]">
        Langues
        <select
          className="input-field"
          value={pairId}
          onChange={(e) => setPairId(e.target.value)}
        >
          {pairs.map((pair) => (
            <option key={pair.id} value={pair.id}>
              {pair.label}
            </option>
          ))}
        </select>
      </label>

      <label className="flex flex-col gap-1.5 text-xs font-medium text-[var(--color-text-faint)]">
        Moteur
        <select
          className="input-field"
          value={engine}
          onChange={(e) => setEngine(e.target.value as EngineName)}
        >
          {(selected?.engines ?? ["helsinki"]).map((name) => (
            <option key={name} value={name}>
              {name === "helsinki" ? "Helsinki-NLP (local, gratuit)" : "DeepL (API)"}
            </option>
          ))}
        </select>
      </label>

      <label className="flex flex-col gap-1.5 text-xs font-medium text-[var(--color-text-faint)]">
        Format
        <select
          className="input-field"
          value={outputFormat}
          onChange={(e) => setOutputFormat(e.target.value as OutputFormat)}
        >
          <option value="cbz">CBZ</option>
          <option value="pdf">PDF</option>
        </select>
      </label>

      <Button
        variant="primary"
        loading={busy}
        disabled={!selected}
        onClick={() => selected && onLaunch({ pair: selected, engine, outputFormat })}
        className="tracking-tight"
      >
        {busy ? "Lancement…" : "Traduire"}
      </Button>

      {error && <p className="w-full text-xs text-[var(--color-danger)]">{error}</p>}
    </div>
  );
}
