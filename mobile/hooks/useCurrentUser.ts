import { useQuery } from "@tanstack/react-query";
import { fetchCurrentUser } from "../services/api/profile";

export function useCurrentUser() {
  return useQuery({
    queryKey: ["account", "current-user"],
    queryFn: fetchCurrentUser,
  });
}
