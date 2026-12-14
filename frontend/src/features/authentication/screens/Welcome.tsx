import type { Role } from "../../../types/navigation";
import { Icon } from "../../../components/common/Icon";
import { Logo, StatusBar, SafetyStrip } from "../../../components/common/Brand";
import { Button } from "../../../components/buttons/Button";
import { PHOTO } from "../../../constants/assets";

export function Welcome({ role, go }: { role: Role; go: (s: string) => void }) {
  const isRider = role === "rider";
  return (
    <div className="screen welcome-screen">
      <StatusBar light />
      <div className="welcome-hero">
        <div className="welcome-brand">
          <Logo light />
          <span>{isRider ? "RIDER" : "PASSENGER"}</span>
        </div>
        <div className="hero-photo">
          <img src={PHOTO} alt="A boda boda rider and passenger" />
          <div className="hero-shield">
            <Icon name="shield" size={22} />
          </div>
        </div>
      </div>
      <div className="welcome-content">
        <span className="eyebrow">HOIMA CITY, UGANDA</span>
        <h1>{isRider ? "Earn more. Ride with confidence." : "Move safely with ZUGU."}</h1>
        <p>
          {isRider
            ? "Join Hoima’s trusted network of verified riders and grow your income on your schedule."
            : "Get matched with verified boda boda riders, track every trip live and arrive with confidence."}
        </p>
        <SafetyStrip />
        <Button onClick={() => go(isRider ? "rider-register" : "register")}>
          {isRider ? "Register as a rider" : "Get started"}
        </Button>
        <Button kind="ghost" onClick={() => go("login")}>
          I already have an account
        </Button>
      </div>
    </div>
  );
}
