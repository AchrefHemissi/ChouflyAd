// Every screen of /app in one place. The URLs are the ones the old app used (web/js/app.js, route()):
//   #               home (list of ads)
//   #settings       settings (appearance, account, usage)
//   #actors         a library (actors, places, brands); #actors/new makes one; #brands/<id> edits a brand
//   #<ad>/<n>       ad <ad>, step n (1-7)
// The app writes them without a slash after "#", as before (app/nav.ts); the router reads #x as #/x.
import { createHashRouter, useParams } from "react-router";
import { Layout } from "./Layout";
import { Placeholder } from "./pages/Placeholder";

const LIBS = ["actors", "places", "brands"] as const;

function Library() {
  const { sub } = useParams();
  return <Placeholder name="library" detail={sub} />;
}
function Ad() {
  // anything else is read as the old app did: the first part is the ad, the second its step
  const { adId, n, "*": rest } = useParams();
  if (rest !== undefined) { const [id, step] = rest.split("/"); return <Placeholder name="ad" detail={`${id} · step ${step ?? "current"}`} />; }
  return <Placeholder name="ad" detail={`${adId} · step ${n ?? "current"}`} />;
}

export const router = createHashRouter([
  {
    path: "/",
    element: <Layout />,
    children: [
      { index: true, element: <Placeholder name="home" /> },
      { path: "settings", element: <Placeholder name="settings" /> },
      ...LIBS.flatMap((kind) => [
        { path: kind, element: <Library key={kind} /> },
        { path: `${kind}/:sub`, element: <Library key={kind} /> },
      ]),
      { path: ":adId", element: <Ad /> },
      { path: ":adId/:n", element: <Ad /> },
      { path: "*", element: <Ad /> },
    ],
  },
]);
