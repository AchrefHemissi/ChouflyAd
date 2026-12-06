// "Delete this ad?" style questions: await confirmBox(title, text, okLabel) -> true when confirmed.
// Same dialog and texts as confirmBox() in web/js/app.js.
import { create } from "zustand";
import { Dialog } from "../components/Dialog";
import { t } from "../lib/i18n";
import { useLang } from "../lib/useLang";

type Ask = { title: string; text: string; ok: string; resolve: (yes: boolean) => void };
const useConfirm = create<{ ask: Ask | null }>(() => ({ ask: null }));

export function confirmBox(title: string, text: string, okLabel?: string): Promise<boolean> {
  return new Promise((resolve) => useConfirm.setState({ ask: { title, text, ok: okLabel || t("delete"), resolve } }));
}

export function ConfirmDialog() {
  useLang();
  const ask = useConfirm((s) => s.ask);
  return (
    <Dialog id="confirmDlg" open={!!ask} onClose={(v) => { ask?.resolve(v === "ok"); useConfirm.setState({ ask: null }); }}>
      <form method="dialog">
        <h2 id="confirmTitle">{ask?.title}</h2>
        <p id="confirmText">{ask?.text}</p>
        <div className="dlg-actions">
          <button className="pill ghost" value="cancel" id="confirmCancel">{t("cancel")}</button>
          <button className="pill danger" value="ok" id="confirmOk">{ask?.ok}</button>
        </div>
      </form>
    </Dialog>
  );
}
