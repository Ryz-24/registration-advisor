import { useEffect, useState } from 'react';

// Runs a function from api.js once and returns its result (null while loading).
export default function useLoad(fn) {
  const [data, setData] = useState(null);
  useEffect(() => { let on = true; fn().then((d) => on && setData(d)); return () => { on = false; }; }, [fn]);
  return data;
}
