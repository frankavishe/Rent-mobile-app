"use client";

import { useTranslations } from "next-intl";

import { Button } from "@/components/ui/button";
import { DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuTrigger } from "@/components/ui/dropdown-menu";
import { useMeta } from "@/lib/meta-context";
import type { ConsoleFlag } from "@/lib/types";

/** Development only: shown when the matching provider runs on its console backend (R8). */
export function SimulateButton({ flag, onSimulate }: { flag: ConsoleFlag; onSimulate: (outcome: "approve" | "decline") => void }) {
  const meta = useMeta();
  const t = useTranslations("simulate");
  if (!meta.console[flag]) return null;
  return (
    <DropdownMenu>
      <DropdownMenuTrigger render={<Button variant="outline" size="sm" data-testid="simulate" />}>
        {t("button")}
      </DropdownMenuTrigger>
      <DropdownMenuContent>
        <DropdownMenuItem onClick={() => onSimulate("approve")}>{t("approve")}</DropdownMenuItem>
        <DropdownMenuItem onClick={() => onSimulate("decline")}>{t("decline")}</DropdownMenuItem>
      </DropdownMenuContent>
    </DropdownMenu>
  );
}
