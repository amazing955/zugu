import { useState } from "react";
import { Icon } from "../../../components/common/Icon";
import { StatusBar, Avatar } from "../../../components/common/Brand";
import { Button } from "../../../components/buttons/Button";

export function Complete({ go }: { go: (s: string) => void }) {
  const [rating, setRating] = useState(0);
  return (
    <div className="screen scroll-screen complete-screen">
      <StatusBar />
      <main className="page">
        <div className="success-mark">
          <Icon name="check" size={34} />
        </div>
        <span className="eyebrow">TRIP COMPLETED</span>
        <h1>You’ve arrived safely</h1>
        <p className="muted">Thank you for riding with ZUGU.</p>
        <div className="fare-total">
          <span>Final fare</span>
          <b>UGX 6,500</b>
          <small>Paid with cash</small>
        </div>
        <div className="journey-card">
          <div>
            <small>FROM</small>
            <b>Kitara Road</b>
          </div>
          <div>
            <small>TO</small>
            <b>Hoima Regional Hospital</b>
          </div>
          <div className="journey-stats">
            <span>
              <b>4.2 km</b>Distance
            </span>
            <span>
              <b>14 min</b>Duration
            </span>
            <span>
              <b>10:26</b>Arrival
            </span>
          </div>
        </div>
        <div className="rate-card">
          <Avatar size={52} rider />
          <h3>How was your ride with Samuel?</h3>
          <div className="stars">
            {[1, 2, 3, 4, 5].map((n) => (
              <button
                onClick={() => setRating(n)}
                className={rating >= n ? "selected" : ""}
                key={n}
              >
                <Icon name="star" size={28} />
              </button>
            ))}
          </div>
          <textarea placeholder="Share feedback (optional)" />
        </div>
        <Button onClick={() => go("home")}>Done</Button>
      </main>
    </div>
  );
}
