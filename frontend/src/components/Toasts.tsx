import { useToasts } from "../lib/toast";

export function Toasts() {
  const list = useToasts((s) => s.list);
  return (
    <div id="toasts" className="toasts" aria-live="polite">
      {list.map((x) => <div key={x.id} className={"toast" + (x.bad ? " bad" : "")}>{x.msg}</div>)}
    </div>
  );
}
