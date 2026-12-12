// Every screen of /app in one place (the addresses: app/nav.ts):
//   /app                       home (list of ads)
//   /app/settings              settings (appearance, account, usage)
//   /app/actors                a library (actors, places, brands); /app/actors/new makes one; /app/brands/<id> edits a brand
//   /app/ads/<ad>/<card>       an ad in the editor, one card open (ad, text, voice…)
import { createBrowserRouter, Navigate, useParams } from "react-router";
import { AdPage } from "./ad/AdPage";
import { Layout } from "./Layout";
import { cardOfPath, fromOldHash, href, setNavigate } from "./nav";
import { Home } from "./pages/Home";
import { Library as LibraryPage, type LibKind } from "./pages/Library";
import { Settings } from "./pages/Settings";

const LIBS = ["actors", "places", "brands"] as const;

function Library({ kind }: { kind: LibKind }) {
  const { sub } = useParams();
  return <LibraryPage kind={kind} sub={sub} />;
}
function Ad() {
  const { adId, step } = useParams();
  return <AdPage id={adId!} card={cardOfPath(step)} />;
}

// Bookmarks and shared links from before the app used paths still open the same screen.
const old = fromOldHash(location.hash);
if (old !== null) history.replaceState(null, "", href(old) + location.search);

export const router = createBrowserRouter([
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
      { path: "ads/:adId/:step?", element: <Ad /> },     // one route, so ads/<ad> -> ads/<ad>/<step> keeps the page
      { path: "*", element: <Navigate to="/" replace /> },
    ],
  },
], { basename: "/app" });

setNavigate(router.navigate);
