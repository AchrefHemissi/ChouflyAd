import { useToasts } from "../lib/toast";

const Alert = () => (
  <svg className="toast-ic" viewBox="0 0 24 24" width="16" height="16" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round">
    <circle cx="12" cy="12" r="9" /><path d="M12 7.5v5.5M12 16.5v.01" />
  </svg>
);

export function Toasts() {
  const list = useToasts((s) => s.list);
  return (
    <div id="toasts" className="toasts" aria-live="polite">
      {list.map((x) => (
        <div key={x.id} className={"toast" + (x.bad ? " bad" : "")} role={x.bad ? "alert" : undefined}>
          {x.bad ? <Alert /> : null}<span>{x.msg}</span>
        </div>
      ))}
    </div>
  );
}
