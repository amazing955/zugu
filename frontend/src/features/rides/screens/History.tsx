import type { Role } from "../../../types/navigation";
import { Icon } from "../../../components/common/Icon";
import { StatusBar } from "../../../components/common/Brand";
import { BottomNav, RiderBottomNav } from "../../../components/navigation/BottomNav";
import { trips } from "../../../constants/prototypeData";

export function History({ role, go }: { role: Role; go: (s: string) => void }) {
  return (
    <div className="screen with-nav scroll-screen">
      <StatusBar />
      <div className="simple-header">
        <div>
          <span className="eyebrow">{role === "rider" ? "YOUR ACTIVITY" : "YOUR JOURNEYS"}</span>
          <h1>Trip history</h1>
        </div>
        <button className="icon-button">
          <Icon name="more" />
        </button>
      </div>
      <div className="segmented">
        <button className="active">All trips</button>
        <button>Completed</button>
        <button>Cancelled</button>
      </div>
      <main className="trip-list">
        {trips.map((t, i) => (
          <button className="trip-item" key={i}>
            <span className={`trip-status ${t[4]}`}>
              <Icon name={t[4] === "complete" ? "check" : "more"} />
            </span>
            <div>
              <b>{t[0]}</b>
              <small>{t[1]}</small>
              <span>{role === "rider" ? "Passenger: Amina N." : `Rider: ${t[2]}`}</span>
            </div>
            <strong>{t[3]}</strong>
            <Icon name="arrow" />
          </button>
        ))}
      </main>
      {role === "rider" ? (
        <RiderBottomNav active="rider-history" go={go} />
      ) : (
        <BottomNav active="history" go={go} />
      )}
    </div>
  );
}
