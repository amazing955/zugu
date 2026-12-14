import { Logo, StatusBar, Verified } from "../../../components/common/Brand";
import { Button } from "../../../components/buttons/Button";
import { Map } from "../../../components/maps/Map";

export function Searching({ go }: { go: (s: string) => void }) {
  return (
    <div className="screen map-screen">
      <StatusBar />
      <Map>
        <div className="search-radar">
          <i />
          <i />
          <span>
            <Logo compact />
          </span>
        </div>
      </Map>
      <div className="search-sheet">
        <div className="handle" />
        <div className="searching-bars">
          <i />
          <i />
          <i />
        </div>
        <h1>Finding your rider</h1>
        <p>Connecting you with a verified rider nearby...</p>
        <div className="search-trust">
          <Verified>Identity verified</Verified>
          <Verified>Motorcycle checked</Verified>
        </div>
        <Button kind="secondary" onClick={() => go("home")}>
          Cancel request
        </Button>
        <button className="demo-link" onClick={() => go("found")}>
          Demo: rider found →
        </button>
      </div>
    </div>
  );
}
