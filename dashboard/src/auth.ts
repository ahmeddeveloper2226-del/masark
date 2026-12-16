import { initializeApp } from "firebase/app";
import {
  createUserWithEmailAndPassword, getAuth, GoogleAuthProvider, onAuthStateChanged, sendPasswordResetEmail,
  signInWithEmailAndPassword, signInWithPopup, signOut,
} from "firebase/auth";

/** Who is signed in. The server checks every token itself; nothing here is a security decision. */
export interface Account {
  uid: string;
  email: string | null;
  name: string | null;
  token: () => Promise<string>;
}

export interface Auth {
  watch: (cb: (a: Account | null) => void) => () => void;
  signIn: (email: string, password: string) => Promise<unknown>;
  signUp: (email: string, password: string) => Promise<unknown>;
  google: () => Promise<unknown>;
  reset: (email: string) => Promise<void>;
  signOut: () => Promise<void>;
}

function firebaseAuth(): Auth {
  // public identifiers of the Firebase web app (not secrets: access is decided by the server)
  const auth = getAuth(initializeApp({
    apiKey: "AIzaSyC-sy0zBfPUTLJztoVVKglXnfg1ifEBznw",
    authDomain: "masark-38cee.firebaseapp.com",
    projectId: "masark-38cee",
    appId: "1:363744534715:web:4adb601f3bc4427603c99e",
  }));
  return {
    watch: (cb) => onAuthStateChanged(auth, (u) =>
      cb(u && { uid: u.uid, email: u.email, name: u.displayName, token: () => u.getIdToken() })),
    signIn: (e, p) => signInWithEmailAndPassword(auth, e, p),
    // the e-mail may already sign in to the student app: the same password opens the (separate) dashboard account
    signUp: (e, p) => createUserWithEmailAndPassword(auth, e, p).catch((err) => {
      if (err?.code !== "auth/email-already-in-use") throw err;
      return signInWithEmailAndPassword(auth, e, p).catch((x) => { throw x?.code === "auth/too-many-requests" ? x : err; });
    }),
    google: () => signInWithPopup(auth, new GoogleAuthProvider()),
    reset: (e) => sendPasswordResetEmail(auth, e),
    signOut: () => signOut(auth),
  };
}

/** `npm run dev` with VITE_FAKE_AUTH=1: the e-mail's first part is the user id, no password check.
 *  Works only against a test API that accepts "fake:" tokens, and is removed from the real build. */
function fakeAuth(): Auth {
  let cb: (a: Account | null) => void = () => {};
  const emit = () => {
    const uid = sessionStorage.getItem("fake");
    cb(uid ? { uid, email: `${uid}@example.test`, name: null, token: async () => `fake:${uid}` } : null);
  };
  const enter = async (email: string) => {
    sessionStorage.setItem("fake", email.split("@")[0]);
    emit();
  };
  return {
    watch: (f) => { cb = f; emit(); return () => {}; },
    signIn: enter,
    signUp: enter,
    google: () => enter("google@x"),
    reset: async () => {},
    signOut: async () => { sessionStorage.removeItem("fake"); emit(); },
  };
}

export const auth: Auth = import.meta.env.DEV && import.meta.env.VITE_FAKE_AUTH ? fakeAuth() : firebaseAuth();
