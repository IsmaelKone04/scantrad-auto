/**
 * Sélection de la paire de langues, du moteur de traduction
 * et du format de sortie avant de lancer une traduction.
 */

import { useEffect, useState } from "react";
import { listLanguages } from "../api/client";
import type { EngineName, LanguagePair, OutputFormat } from "../api/types";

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

  const selectStyle =
    "rounded-lg border border-slate-600 bg-slate-800 px-3 py-2 text-sm text-slate-100 " +
    "focus:border-indigo-400 focus:outline-none";

  return (
    <div className="flex flex-wrap items-end gap-3">
      <label className="flex flex-col gap-1 text-xs text-slate-400">
        Langues
        <select
          className={selectStyle}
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

      <label className="flex flex-col gap-1 text-xs text-slate-400">
        Moteur
        <select
          className={selectStyle}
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

      <label className="flex flex-col gap-1 text-xs text-slate-400">
        Format
        <select
          className={selectStyle}
          value={outputFormat}
          onChange={(e) => setOutputFormat(e.target.value as OutputFormat)}
        >
          <option value="cbz">CBZ</option>
          <option value="pdf">PDF</option>
        </select>
      </label>

      <button
        type="button"
        disabled={busy || !selected}
        onClick={() => selected && onLaunch({ pair: selected, engine, outputFormat })}
        className="rounded-lg bg-indigo-600 px-5 py-2 text-sm font-semibold text-white transition
                   hover:bg-indigo-500 disabled:cursor-not-allowed disabled:opacity-50"
      >
        {busy ? "Lancement…" : "Traduire"}
      </button>

      {error && <p className="w-full text-xs text-red-400">{error}</p>}
    </div>
  );
}
