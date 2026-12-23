"""Installation des outils externes (SPEC.md §11.3).

Règles :
- téléchargement uniquement chez l'éditeur (winget si le paquet pointe chez l'éditeur, sinon URL officielle) ;
- chaque fichier est vérifié AVANT exécution : SHA-256 attendue, et signature de l'éditeur quand elle existe ;
  en cas d'écart le fichier est supprimé et l'installation de cet outil s'arrête avec un message clair ;
- un outil déjà présent est réutilisé ; une version différente est signalée, jamais remplacée sans accord ;
- Steam : on ouvre la page d'installation officielle dans Steam, jamais d'identifiants demandés ;
- sans Internet ou sans winget : lien officiel + possibilité de choisir un fichier déjà téléchargé ;
- la désinstallation ne propose de retirer que les outils installés par Gpu-auto-tweak.

Les accès au réseau, à winget, aux signatures et l'exécution des installateurs passent par des
interfaces : en partie A elles sont imitées (« faux téléchargements ») ; les versions Windows réelles
sont écrites en partie B.
"""

from __future__ import annotations

import hashlib
import json
import re
import tempfile
import zipfile
from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import Path, PurePosixPath
from typing import Protocol

from ..langue import trt
from .manifeste import OutilExterne, domaine_autorise, github

TAILLE_MAX_PROGRAMME = 512 * 1024 * 1024  # un fichier d'archive plus gros n'est pas décompressé
# « CN=Nom, O="Nom, Inc." » : une virgule entre guillemets ne sépare rien (sinon, « OU="x, CN=Autre" » tromperait).
PARTIES_DU_NOM = re.compile(r'([^,="]+)=\s*("(?:[^"]|"")*"|[^,]*)')


class HorsLigne(Exception):
    pass


class ErreurTelechargement(Exception):
    pass


class Telechargeur(Protocol):
    def telecharger(self, url: str, destination: Path) -> None: ...


class Winget(Protocol):
    def disponible(self) -> bool: ...

    def url_installateur(self, identifiant: str, version: str) -> str | None:
        """Adresse de l'installateur indiquée par le manifeste winget (dépôt communautaire)."""

    def telecharger(self, identifiant: str, version: str, dossier: Path) -> Path: ...


class GitHub(Protocol):
    def fichiers_version(self, compte: str, depot: str, tag: str) -> list[tuple[str, str]]:
        """(nom, adresse de téléchargement) des fichiers d'une version publiée (API officielle de GitHub)."""


class Signatures(Protocol):
    def signataire(self, fichier: Path) -> str | None:
        """Nom du signataire si la signature est valide, sinon None."""


class Executeur(Protocol):
    def installer(self, fichier: Path, options: list[str]) -> int: ...
    def ouvrir(self, adresse: str) -> None: ...
    def desinstaller(self, outil_id: str) -> int: ...


class Detecteur(Protocol):
    def version_installee(self, outil: OutilExterne) -> str | None: ...


class Etat(StrEnum):
    INSTALLE = "installé"
    REUTILISE = "déjà présent, réutilisé"
    VERSION_DIFFERENTE = "déjà présent dans une autre version (signalé, non remplacé)"
    REFUSE = "refusé (vérification échouée)"
    MANUEL = "à télécharger à la main"
    ACTION_STEAM = "installation à terminer dans Steam"
    IGNORE = "non choisi"
    ECHEC = "échec de l'installation"


@dataclass
class Ligne:
    outil: OutilExterne
    etat: Etat
    message: str = ""


@dataclass
class RapportInstallation:
    lignes: list[Ligne] = field(default_factory=list)

    def par_id(self, i: str) -> Ligne:
        return next(x for x in self.lignes if x.outil.id == i)

    def tests_impossibles(self) -> list[str]:
        """Types de charge qu'aucun outil disponible ne couvre."""
        ok = {Etat.INSTALLE, Etat.REUTILISE, Etat.VERSION_DIFFERENTE}
        couverts = {c for x in self.lignes if x.etat in ok for c in x.outil.requis_pour}
        tous = {c for x in self.lignes for c in x.outil.requis_pour}
        return sorted(tous - couverts)


def signataire_conforme(sujet: str, attendu: str) -> bool:
    """Nom commun (CN) du certificat ÉGAL au signataire attendu (casse ignorée) : « Maxon » ne valide pas
    « Maxon Imitation Ltd ». Le nom exact de chaque éditeur est relevé sur le PC (« à tester sur le PC »)."""
    cn = sujet
    for cle, valeur in PARTIES_DU_NOM.findall(sujet):
        if cle.strip().upper() == "CN" and valeur.strip():
            cn = valeur.strip()
            break
    if cn.startswith('"') and cn.endswith('"'):
        cn = cn[1:-1].replace('""', '"')
    return cn.strip().casefold() == attendu.strip().casefold()


def _mauvaise_empreinte(o: OutilExterne, attendue: str) -> str:
    return trt("L'empreinte du fichier de {outil} ne correspond pas à la version testée (attendue : {attendue}…). "
               "Le fichier a été supprimé et rien n'a été installé.", outil=o.nom, attendue=attendue[:12])


def sha256(fichier: Path) -> str:
    h = hashlib.sha256()
    with open(fichier, "rb") as f:
        for bloc in iter(lambda: f.read(1 << 20), b""):
            h.update(bloc)
    return h.hexdigest().upper()


class GestionnaireOutils:
    def __init__(self, outils: list[OutilExterne], telechargeur: Telechargeur, winget: Winget,
                 signatures: Signatures, executeur: Executeur, detecteur: Detecteur, dossier: Path,
                 github: GitHub | None = None) -> None:
        self.outils = outils
        self.gh = github
        self.t, self.w, self.sig, self.ex, self.det = telechargeur, winget, signatures, executeur, detecteur
        self.dossier = dossier
        self.dossier.mkdir(parents=True, exist_ok=True)

    # ------------------------------------------------------------------ écran de choix
    def ecran(self) -> list[dict[str, object]]:
        """Ce qu'affiche l'écran des outils : rôle, éditeur, source, taille, licence, case à cocher."""
        return [{"id": o.id, "nom": o.nom, "role": o.role, "editeur": o.editeur, "source": o.lien_officiel,
                 "taille_octets": o.taille_octets or None, "licence": o.licence, "url_licence": o.url_licence,
                 "facultatif": o.facultatif, "coche": o.coche_par_defaut, "present": self.det.version_installee(o)}
                for o in self.outils]

    def choix_par_defaut(self) -> set[str]:
        """Cases cochées d'office : ce qu'installe « Tout accepter et installer » si rien n'est changé."""
        return {o.id for o in self.outils if o.coche_par_defaut}

    # ------------------------------------------------------------------ installation
    def installer(self, choisis: set[str], accord: bool, remplacer: set[str] | None = None) -> RapportInstallation:
        rapport = RapportInstallation()
        for o in self.outils:
            if not accord or (o.id not in choisis and o.facultatif):
                rapport.lignes.append(Ligne(o, Etat.IGNORE))
                continue
            rapport.lignes.append(self._installer_un(o, (remplacer or set())))
        return rapport

    def _installer_un(self, o: OutilExterne, remplacer: set[str]) -> Ligne:
        present = self.det.version_installee(o)
        if present is not None:
            if present == o.version:
                return Ligne(o, Etat.REUTILISE, trt("{outil} {version} est déjà installé : il est réutilisé.",
                                                 outil=o.nom, version=present))
            if o.id not in remplacer:
                return Ligne(o, Etat.VERSION_DIFFERENTE, trt(
                    "{outil} {version} est installé ; la version testée est {testee}. Il n'est pas remplacé sans "
                    "votre accord.", outil=o.nom, version=present, testee=o.version))
        if o.type_source == "steam":
            self.ex.ouvrir(f"steam://install/{o.valeur_source}")
            return Ligne(o, Etat.ACTION_STEAM, trt(
                "La page d'installation officielle s'ouvre dans Steam : Steam télécharge et vérifie les fichiers. "
                "Gpu-auto-tweak ne demande jamais vos identifiants Steam."))
        if o.type_source == "page":
            return Ligne(o, Etat.MANUEL, self._message_manuel(o, trt("téléchargement depuis la page officielle")))
        if not (o.sha256 or o.sha256_programme):
            return Ligne(o, Etat.MANUEL, self._message_manuel(
                o, trt("l'empreinte de la version testée n'a pas encore été relevée")))
        try:
            return self._verifier_et_installer(o, self._telecharger(o))
        except HorsLigne:
            return Ligne(o, Etat.MANUEL, self._message_manuel(o, trt("pas de connexion à Internet")))
        except ErreurTelechargement as e:
            return Ligne(o, Etat.MANUEL, self._message_manuel(o, trt("le téléchargement a échoué ({erreur})",
                                                                      erreur=e)))
        except (OSError, ValueError, zipfile.BadZipFile) as e:  # disque plein, fichier retenu par l'antivirus…
            return Ligne(o, Etat.ECHEC, trt("{outil} n'a pas pu être installé ({erreur}).", outil=o.nom, erreur=e))

    def _telecharger(self, o: OutilExterne) -> Path:
        tmp = Path(tempfile.mkdtemp(dir=self.dossier))
        if o.type_source == "winget":
            # Les manifestes winget sont écrits par la communauté : winget n'est utilisé que si l'adresse qu'il
            # télécharge est bien chez l'éditeur. Sinon, téléchargement direct chez l'éditeur.
            if self.w.disponible():
                adresse = self.w.url_installateur(o.valeur_source, o.version)
                if adresse and domaine_autorise(adresse, o.domaines_editeur):
                    return self.w.telecharger(o.valeur_source, o.version, tmp)
            if not o.url_editeur:
                raise ErreurTelechargement(trt("winget est absent ou télécharge ailleurs que chez l'éditeur, et "
                                               "aucune adresse de l'éditeur n'est connue"))
            url = o.url_editeur  # même fichier, directement chez l'éditeur
        elif o.type_source == "github":
            url = self._fichier_github(o)
        else:
            url = o.valeur_source
        destination = tmp / Path(url.split("?")[0]).name
        self.t.telecharger(url, destination)
        return destination

    def _fichier_github(self, o: OutilExterne) -> str:
        """Le fichier de la version publiée, lu dans la liste officielle de GitHub (pas de nom supposé)."""
        if self.gh is None:
            raise ErreurTelechargement(trt("liste des fichiers GitHub indisponible"))
        compte, depot, tag = github(o.valeur_source)
        fichiers = self.gh.fichiers_version(compte, depot, tag)
        candidats = [(n, u) for n, u in fichiers if re.search(o.motif_fichier, n)]
        if len(candidats) != 1:
            raise ErreurTelechargement(trt(
                "un seul fichier attendu dans la version {version}, trouvés : {n} (tous les fichiers : {fichiers})",
                version=tag, n=len(candidats), fichiers=", ".join(n for n, _ in fichiers) or "-"))
        nom, url = candidats[0]
        if not domaine_autorise(url, o.domaines_editeur):
            raise ErreurTelechargement(trt("adresse de {fichier} hors du compte de l'éditeur ({adresse})",
                                           fichier=nom, adresse=url))
        return url

    def _programme(self, o: OutilExterne, fichier: Path) -> Path | None:
        """Le programme dont l'empreinte est celle de la version testée : le fichier lui-même, ou un fichier
        de l'archive ZIP (décompressée dans un dossier temporaire, chemins contrôlés)."""
        attendue = o.sha256_programme.upper()
        if sha256(fichier) == attendue:
            return fichier
        if not zipfile.is_zipfile(fichier):
            return None
        dossier = Path(tempfile.mkdtemp(dir=self.dossier))
        with zipfile.ZipFile(fichier) as z:
            for membre in z.infolist():
                brut = membre.filename.replace("\\", "/")
                nom = PurePosixPath(brut)  # noms d'archive ZIP : toujours « / », quel que soit le système
                if (membre.is_dir() or brut.startswith("/") or ":" in brut or ".." in nom.parts
                        or membre.file_size > TAILLE_MAX_PROGRAMME):
                    continue  # jamais d'écriture hors du dossier temporaire, ni de fichier démesuré
                cible = dossier / nom.name
                with z.open(membre) as source, open(cible, "wb") as destination:
                    destination.write(source.read())
                if sha256(cible) == attendue:
                    return cible
                cible.unlink()
        return None

    def _verifier_et_installer(self, o: OutilExterne, fichier: Path) -> Ligne:
        if o.sha256_programme:
            if o.sha256 and sha256(fichier) != o.sha256.upper():
                fichier.unlink(missing_ok=True)
                return Ligne(o, Etat.REFUSE, _mauvaise_empreinte(o, o.sha256))
            programme = self._programme(o, fichier)
            if programme is None:
                fichier.unlink(missing_ok=True)
                return Ligne(o, Etat.REFUSE, _mauvaise_empreinte(o, o.sha256_programme))
            fichier = programme
            obtenue = attendue = o.sha256_programme.upper()
        else:
            obtenue, attendue = sha256(fichier), o.sha256.upper()
        if obtenue != attendue:
            fichier.unlink(missing_ok=True)
            return Ligne(o, Etat.REFUSE, _mauvaise_empreinte(o, o.sha256))
        if o.signataire:
            s = self.sig.signataire(fichier)
            if s is None or not signataire_conforme(s, o.signataire):
                fichier.unlink(missing_ok=True)
                return Ligne(o, Etat.REFUSE, trt(
                    "La signature numérique de {outil} n'est pas celle de {attendu} ({trouve}). Le fichier a été "
                    "supprimé et rien n'a été installé.", outil=o.nom, attendu=o.signataire,
                    trouve=s or trt("absente ou invalide")))
        code = self.ex.installer(fichier, o.options_silencieuses)
        if code != 0:
            return Ligne(o, Etat.ECHEC, trt("L'installateur de {outil} a renvoyé le code {code}.", outil=o.nom,
                                            code=code))
        self._noter_installe(o)
        return Ligne(o, Etat.INSTALLE, trt("{outil} {version} installé et vérifié.", outil=o.nom, version=o.version))

    def installer_fichier_local(self, outil_id: str, fichier: Path) -> Ligne:
        """Sans Internet : l'utilisateur choisit un fichier déjà téléchargé, vérifié de la même façon."""
        o = next(x for x in self.outils if x.id == outil_id)
        if not (o.sha256 or o.sha256_programme):
            return Ligne(o, Etat.MANUEL, self._message_manuel(o, trt("empreinte de référence pas encore relevée")))
        copie = Path(tempfile.mkdtemp(dir=self.dossier)) / fichier.name
        copie.write_bytes(fichier.read_bytes())
        return self._verifier_et_installer(o, copie)

    def _message_manuel(self, o: OutilExterne, raison: str) -> str:
        return trt("{outil} : {raison}. Lien officiel : {lien}", outil=o.nom, raison=raison, lien=o.lien_officiel)

    # ------------------------------------------------------------------ registre et désinstallation
    def _registre(self) -> Path:
        return self.dossier / "installes.json"

    def installes_par_nous(self) -> list[str]:
        try:
            ids = json.loads(self._registre().read_text(encoding="utf-8"))
        except (OSError, ValueError, RecursionError):
            return []
        return [i for i in ids if isinstance(i, str)] if isinstance(ids, list) else []

    def _noter_installe(self, o: OutilExterne) -> None:
        ids = self.installes_par_nous()
        if o.id not in ids:
            ids.append(o.id)
        self._registre().write_text(json.dumps(ids), encoding="utf-8")

    def desinstallables(self) -> list[OutilExterne]:
        """Seuls les outils installés par Gpu-auto-tweak sont proposés à la désinstallation."""
        ids = set(self.installes_par_nous())
        return [o for o in self.outils if o.id in ids]

    def desinstaller(self, garder: set[str]) -> list[str]:
        retires = []
        for o in self.desinstallables():
            if o.id not in garder and self.ex.desinstaller(o.id) == 0:
                retires.append(o.id)
        restants = [i for i in self.installes_par_nous() if i not in retires]
        self._registre().write_text(json.dumps(restants), encoding="utf-8")
        return retires
