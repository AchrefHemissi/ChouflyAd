// Settings: credits and usage, appearance, account, deleting the account.
import "@/styles/tw.css";
import { useEffect, useState, type ReactNode } from "react";
import { create } from "zustand";
import { Link } from "react-router";
import { Download, ExternalLink } from "lucide-react";
import {
  AlertDialog, AlertDialogAction, AlertDialogCancel, AlertDialogContent, AlertDialogDescription, AlertDialogFooter,
  AlertDialogHeader, AlertDialogTitle, AlertDialogTrigger,
} from "@/components/ui/alert-dialog";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { PasswordInput } from "@/components/PasswordInput";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Separator } from "@/components/ui/separator";
import { Switch } from "@/components/ui/switch";
import { Table, TableBody, TableCell, TableRow } from "@/components/ui/table";
import { ToggleGroup, ToggleGroupItem } from "@/components/ui/toggle-group";
import { api } from "../../lib/api";
import { LANGS, errText, setLang, t, type ApiError } from "../../lib/i18n";
import { toast } from "../../lib/toast";
import { useLang } from "../../lib/useLang";
import { adPath, to } from "../nav";
import { useSession } from "../session";
import { DISPLAY, LOCALE, cr, day } from "../shared/format";
import { undoSecs } from "../shared/grace";
import { useMainClass } from "../slots";

type Grant = { pack: string; left: number; expired: boolean; expires_at: number; created_at: number };
type Usage = {
  balance: number; held: number; ads_left: number; short_ad?: boolean; grants: Grant[]; used_month: number; used_total: number;
  per_ad: { ad_id: string; name: string; credits: number; deleted?: boolean }[];
  assistant?: { used: number; limit: number; resets_at: number };   // the chat: free, a daily limit
};

// Loaded when the page opens.
const useUsage = create<{ usage: Usage | null }>(() => ({ usage: null }));
async function loadUsage() {
  try { useUsage.setState({ usage: await api<Usage>("/api/account/usage") }); } catch (_) { /* shown as a toast */ }
}

function Row({ title, sub, children, first }: { title: string; sub?: string; children: ReactNode; first?: boolean }) {
  return (
    <>
      {first ? null : <Separator />}
      <div className="flex flex-col gap-3 py-4 sm:flex-row sm:items-center sm:justify-between sm:gap-8">
        <div className="min-w-0 max-w-[44ch]">
          <div className="text-[15px] font-medium leading-snug">{title}</div>
          {sub ? <div className="mt-0.5 text-sm text-muted-foreground">{sub}</div> : null}
        </div>
        <div className="flex shrink-0 sm:justify-end">{children}</div>
      </div>
    </>
  );
}

function Seg<T extends string | number>({ label, value, options, onPick }: {
  label: string; value: T; options: { v: T; name: string; lang?: string }[]; onPick: (v: T) => void;
}) {
  return (
    <ToggleGroup type="single" variant="outline" aria-label={label} value={String(value)}
      onValueChange={(v) => { if (v) onPick(options.find((o) => String(o.v) === v)!.v); }}>
      {options.map((o) => (
        <ToggleGroupItem key={String(o.v)} value={String(o.v)} lang={o.lang}
          className="h-9 px-3.5 data-[state=on]:bg-primary/15 data-[state=on]:text-primary">{o.name}</ToggleGroupItem>
      ))}
    </ToggleGroup>
  );
}

export function Settings() {
  const { lang } = useLang();
  useMainClass("settings");
  const me = useSession((s) => s.me)!;
  const usage = useUsage((s) => s.usage);
  const [disp, setDisp] = useState(() => DISPLAY()?.get() || { size: "m", motion: "on" });
  const [undo, setUndo] = useState(undoSecs);
  const [pw, setPw] = useState("");
  const [delErr, setDelErr] = useState<ApiError | null>(null);
  const [deleting, setDeleting] = useState(false);

  useEffect(() => { loadUsage(); }, []);

  const C: Usage = usage || { balance: 0, held: 0, ads_left: 0, grants: [], used_month: 0, used_total: 0, per_ad: [] };
  const live = C.grants.filter((g) => !g.expired && g.left > 0);
  const expiry = live.length ? Math.min(...live.map((g) => g.expires_at)) : 0;
  const trialLeft = live.some((g) => g.pack === "essai");
  const plan = live.filter((g) => g.pack !== "essai").sort((a, b) => b.created_at - a.created_at)[0] || live[0];
  const until = (ts: number) => new Date(ts * 1000).toLocaleDateString(LOCALE());

  const setDisplay = (k: "size" | "motion", v: string) => { const d = DISPLAY(); if (!d) return; d.set(k, v); setDisp(d.get()); };

  async function deleteAccount() {
    setDeleting(true);
    try {
      const r = await fetch("/api/account", { method: "DELETE", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ password: pw }) });
      if (r.ok) { location.href = "/"; return; }
      let b: { detail?: string; params?: ApiError["params"]; ref?: string } = {};
      try { b = await r.json(); } catch (_) { /* not JSON */ }
      setDelErr({ code: b.detail || "generic", params: b.params, ref: b.ref });
    } finally { setDeleting(false); }
  }

  return (
    <div className="mx-auto flex max-w-[860px] flex-col gap-5 pb-24 pt-7">
      <h1 className="text-[34px] font-medium tracking-tight">{t("settings")}</h1>

      <Card className="gap-0 border-border bg-card py-0 shadow-none">
        <CardHeader className="px-6 pb-1 pt-6">
          <CardTitle className="text-lg font-medium">{t("usage_title")}</CardTitle>
        </CardHeader>
        <CardContent className="px-6 pb-2">
          <div className="grid grid-cols-1 gap-3 py-4 sm:grid-cols-3">
            <div className="rounded-lg border border-border p-4">
              <div className="flex items-center gap-2 text-sm text-muted-foreground">{t("credits_balance")}
                {trialLeft ? <Badge variant="secondary" className="font-normal">{t("trial_mark")}</Badge> : null}</div>
              <div className="mt-1 text-3xl font-medium tabular-nums">{cr(C.balance)}</div>
              <div className="mt-1 text-sm text-muted-foreground">{!C.ads_left && C.short_ad ? t("ads_left_short_ad") : t("ads_left", { n: C.ads_left })}</div>
            </div>
            <div className="rounded-lg border border-border p-4">
              <div className="text-sm text-muted-foreground">{t("your_plan")}</div>
              <div className="mt-1 text-xl font-medium">{plan ? t("pack_" + plan.pack) : "—"}</div>
              <div className="mt-1 text-sm text-muted-foreground">{expiry ? t("valid_until", { d: until(expiry) }) : ""}</div>
              <a className="mt-2 inline-block text-sm text-primary no-underline hover:underline" href="/#pricing">{t("see_plans")}</a>
            </div>
            <div className="rounded-lg border border-border p-4">
              <div className="text-sm text-muted-foreground">{t("used_month")}</div>
              <div className="mt-1 text-3xl font-medium tabular-nums">{cr(C.used_month)}</div>
              <div className="mt-1 text-sm text-muted-foreground">{C.held ? t("credits_held", { n: C.held }) : ""}</div>
            </div>
          </div>
          <Separator />
          {C.assistant ? (() => {
            const A = C.assistant, pct = Math.min(100, Math.round((A.used / Math.max(1, A.limit)) * 100));
            const at = new Date(A.resets_at * 1000).toLocaleTimeString(LOCALE(), { hour: "2-digit", minute: "2-digit" });
            return (
              <div className="py-4" id="chatUsage">
                <div className="flex items-baseline justify-between gap-3">
                  <div className="text-[15px] font-medium">{t("chat_usage")}</div>
                  <div className="text-sm tabular-nums text-muted-foreground">{t("chat_used", { n: A.used, m: A.limit })}</div></div>
                <div className="mt-2 h-2 overflow-hidden rounded-full bg-muted" role="progressbar" aria-label={t("chat_usage")}
                  aria-valuemin={0} aria-valuemax={A.limit} aria-valuenow={A.used}>
                  <div className={`h-full rounded-full ${pct >= 100 ? "bg-destructive" : "bg-primary"}`} style={{ width: `${pct}%` }} /></div>
                <div className="mt-1.5 text-sm text-muted-foreground">{t(pct >= 100 ? "chat_full" : "chat_free", { t: at })}</div>
              </div>
            );
          })() : null}
          <Separator />
          <div className="py-4">
            <div className="text-[15px] font-medium">{t("used_per_ad")}</div>
            <div className="mt-0.5 text-sm text-muted-foreground">{t("credits_refund_note")}</div>
            {C.per_ad.length ? (
              <Table className="mt-3">
                <TableBody>{C.per_ad.map((a, i) => (
                  <TableRow key={i} className="border-border">
                    <TableCell className="py-2.5 ps-0">{a.deleted ? <span className="text-muted-foreground">{t("deleted_ad")}</span>
                      : <Link to={to(adPath(a.ad_id))} className="text-foreground no-underline hover:text-primary">{a.name}</Link>}</TableCell>
                    <TableCell className="py-2.5 pe-0 text-end tabular-nums text-muted-foreground">{cr(a.credits)}</TableCell>
                  </TableRow>
                ))}</TableBody>
              </Table>
            ) : <div className="mt-3 text-sm text-muted-foreground">{t("no_usage")}</div>}
          </div>
        </CardContent>
      </Card>

      <Card className="gap-0 border-border bg-card py-0 shadow-none">
        <CardHeader className="px-6 pb-1 pt-6"><CardTitle className="text-lg font-medium">{t("appearance")}</CardTitle></CardHeader>
        <CardContent className="px-6 pb-2">
          <Row first title={t("language")} sub={t("language_sub")}>
            <Seg label={t("language")} value={lang} options={LANGS.map((l) => ({ v: l.code, name: l.name, lang: l.code }))} onPick={setLang} />
          </Row>
          <Row title={t("disp_size")} sub={t("disp_size_sub")}>
            <Seg label={t("disp_size")} value={disp.size} options={["m", "l", "xl"].map((v) => ({ v, name: t("disp_size_" + v) }))} onPick={(v) => setDisplay("size", v)} />
          </Row>
          <Row title={t("undo_title")} sub={t("undo_sub")}>
            <Seg label={t("undo_title")} value={undo} options={[0, 3, 5, 10].map((v) => ({ v, name: v ? t("undo_secs", { n: v }) : t("undo_off") }))}
              onPick={(v) => { try { localStorage.setItem("undo_secs", String(v)); } catch (_) { /* blocked */ } setUndo(v); toast(t("saved")); }} />
          </Row>
          <Row title={t("disp_motion")} sub={t("disp_motion_sub")}>
            <Switch checked={disp.motion === "off"} aria-label={t("disp_motion")} onCheckedChange={(on) => setDisplay("motion", on ? "off" : "on")} />
          </Row>
        </CardContent>
      </Card>

      <Card className="gap-0 border-border bg-card py-0 shadow-none">
        <CardHeader className="px-6 pb-1 pt-6"><CardTitle className="text-lg font-medium">{t("account")}</CardTitle></CardHeader>
        <CardContent className="px-6 pb-2">
          {me.name ? <Row first title={t("f_name")}><span className="text-sm text-muted-foreground">{me.name}</span></Row> : null}
          <Row first={!me.name} title={t("f_email")}><span className="text-sm text-muted-foreground" dir="ltr">{me.email}</span></Row>
          <Row title={t("member_since")}><span className="text-sm text-muted-foreground">{day(me.created_at)}</span></Row>
          <Row title={t("export_title")} sub={t("export_sub")}>
            <Button variant="outline" asChild><a href="/api/account/export" download className="text-foreground no-underline"><Download />{t("export_btn")}</a></Button>
          </Row>
          <Row title={t("documents")}>
            <div className="flex gap-4 text-sm">
              <a className="inline-flex items-center gap-1 text-muted-foreground no-underline hover:text-foreground" href="/privacy" target="_blank">{t("privacy_link")}<ExternalLink className="size-3.5" /></a>
              <a className="inline-flex items-center gap-1 text-muted-foreground no-underline hover:text-foreground" href="/terms" target="_blank">{t("terms_link")}<ExternalLink className="size-3.5" /></a>
            </div>
          </Row>
        </CardContent>
      </Card>

      <Card className="gap-0 border-destructive/30 bg-card py-0 shadow-none">
        <CardHeader className="px-6 pb-1 pt-6">
          <CardTitle className="text-lg font-medium">{t("delete_title")}</CardTitle>
          <CardDescription className="max-w-[60ch]">{t("delete_sub")}</CardDescription>
        </CardHeader>
        <CardContent className="px-6 pb-6 pt-4">
          <div className="flex flex-col gap-3 sm:flex-row sm:items-end">
            <div className="grid w-full max-w-sm gap-2">
              <Label htmlFor="delPw" className="text-sm font-normal text-muted-foreground">{t("delete_pw")}</Label>
              <PasswordInput as={Input} id="delPw" autoComplete="current-password" value={pw}
                aria-invalid={!!delErr} onChange={(e) => { setPw(e.target.value); setDelErr(null); }} />
            </div>
            <AlertDialog>
              <AlertDialogTrigger asChild>
                <Button variant="destructive" disabled={deleting || !pw}>{t("delete_btn")}</Button>
              </AlertDialogTrigger>
              <AlertDialogContent>
                <AlertDialogHeader>
                  <AlertDialogTitle>{t("delete_title")}</AlertDialogTitle>
                  <AlertDialogDescription>{t("delete_sub")}</AlertDialogDescription>
                </AlertDialogHeader>
                <AlertDialogFooter>
                  <AlertDialogCancel>{t("cancel")}</AlertDialogCancel>
                  <AlertDialogAction variant="destructive" onClick={deleteAccount}>{t("delete_btn")}</AlertDialogAction>
                </AlertDialogFooter>
              </AlertDialogContent>
            </AlertDialog>
          </div>
          {delErr ? <p className="mt-3 text-sm text-destructive" role="alert">{errText(delErr)}</p> : null}
        </CardContent>
      </Card>
    </div>
  );
}
