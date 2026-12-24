import { errorText } from "../helpers";

function ErrorBox({ error, t }) {
  if (!error) return null;
  return <div className="notice" role="alert"><strong>{errorText(error, t)}</strong></div>;
}

export default ErrorBox;
