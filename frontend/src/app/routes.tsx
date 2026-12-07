// Every screen of /app in one place. The URLs are the ones the old app used (web/js/app.js, route()):
//   #               home (list of ads)
//   #settings       settings (appearance, account, usage)
//   #actors         a library (actors, places, brands); #actors/new makes one; #brands/<id> edits a brand
//   #<ad>/<n>       ad <ad>, step n (1-7)
// The app writes them without a slash after "#", as before (app/nav.ts); the router reads #x as #/x.
import { createHashRouter, useParams } from "react-router";
import { AdPage } from "./ad/AdPage";
import { Layout } from "./Layout";
import { Home } from "./pages/Home";
import { Library as LibraryPage, type LibKind } from "./pages/Library";
import { Settings } from "./pages/Settings";

const LIBS = ["actors", "places", "brands"] as const;

function Library({ kind }: { kind: LibKind }) {
  const { sub } = useParams();
  return <LibraryPage kind={kind} sub={sub} />;
}
function Ad() {
  // anything else is read as the old app did: the first part is the ad, the second its step (1-7)
  const { adId, n, "*": rest } = useParams();
  const [id, step] = rest !== undefined ? rest.split("/") : [adId, n];
  return <AdPage id={id!} n={step ? +step - 1 : null} />;
}

export const router = createHashRouter([
  {
    path: "/",
    element: <Layout />,
    children: [
      { index: true, element: <Home /> },
      { path: "settings", element: <Settings /> },
      ...LIBS.flatMap((kind) => [
        { path: kind, element: <Library key={kind} kind={kind} /> },
        { path: `${kind}/:sub`, element: <Library key={kind} kind={kind} /> },
      ]),
      { path: ":adId/:n?", element: <Ad /> },     // one route, so #<ad> -> #<ad>/<n> keeps the page
      { path: "*", element: <Ad /> },
    ],
  },
]);
