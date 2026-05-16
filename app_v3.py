import streamlit as st
import yfinance as yf
import math

# Configuration complète et propre de la page
st.set_page_config(page_title="Analyseur Financier Pro", page_icon="📊", layout="wide")

# Titre principal de l'application web
st.title("📊 Mon Analyseur Financier Automatique v3")
st.write("Entrez le symbole boursier d'une entreprise pour générer instantanément son tableau de bord financier personnalisé.")

# Barre de recherche globale
ticker_symbole = st.text_input("🔍 Entrez le symbole (ex: AAPL pour Apple, MSFT pour Microsoft, SAF.PA pour Safran) :", value="AAPL").upper().strip()

if ticker_symbole:
    with st.spinner(f"Récupération des données en direct pour {ticker_symbole}..."):
        try:
            # Connexion sécurisée à Yahoo Finance
            action = yf.Ticker(ticker_symbole)
            info = action.info

            # Vérification stricte de l'existence des données pour éviter les plantages
            if not info or ('shortName' not in info and 'longName' not in info):
                st.error("❌ Impossible de trouver cette entreprise. Vérifiez le symbole saisi (ex: AAPL, SAF.PA).")
            else:
                # Récupération du nom de l'entreprise
                nom = info.get('longName') or info.get('shortName') or ticker_symbole
                
                # FONCTION INTERNE DE SÉCURITÉ : convertit n'importe quelle valeur instable de Yahoo en un nombre propre (float)
                def securiser_valeur(cle, multiplicateur=1.0, valeur_defaut=0.0):
                    val = info.get(cle)
                    if val is None:
                        return valeur_defaut
                    try:
                        return float(val) * multiplicateur
                    except (ValueError, TypeError):
                        return valeur_defaut

                # 1. Extraction ultra-sécurisée des données fondamentales
                prix_actuel = securiser_valeur('currentPrice') or securiser_valeur('regularMarketPrice') or securiser_valeur('navPrice') or 0.0
                capitalisation = securiser_valeur('marketCap', 1 / 1_000_000)
                
                dette_brute = securiser_valeur('totalDebt', 1 / 1_000_000)
                tresorerie = securiser_valeur('totalCash', 1 / 1_000_000)
                dette_nette = dette_brute - tresorerie
                ebitda = securiser_valeur('ebitda', 1 / 1_000_000)
                
                ca = securiser_valeur('totalRevenue', 1 / 1_000_000)
                
                # Conversion propre des taux et marges (yfinance renvoie souvent 0.15 pour 15%)
                marge_exploit = securiser_valeur('operatingMargins', 100.0)
                marge_nette = securiser_valeur('profitMargins', 100.0)
                roe = securiser_valeur('returnOnEquity', 100.0)
                
                bna = securiser_valeur('trailingEps') or securiser_valeur('forwardEps') or 0.0
                per = securiser_valeur('trailingPE') or 0.0
                actif_net_action = securiser_valeur('bookValue') or 0.0
                
                # 2. Calculs internes (zéro division par zéro possible)
                ratio_dette_ebitda = dette_nette / ebitda if ebitda > 0 else 0.0
                
                # SÉCURITÉ CRITIQUE FORMULE DE GRAHAM : interdit le calcul si le produit est négatif ou égal à zéro
                produit_graham = 22.5 * bna * actif_net_action
                prix_graham = math.sqrt(produit_graham) if produit_graham > 0 else 0.0

                # --- INTERFACE GRAPHIQUE VISUELLE ---
                st.markdown(f"## 🏢 {nom} ({ticker_symbole})")
                
                # Ligne du haut (Prix et Capitalisation)
                col_head1, col_head2 = st.columns(2)
                with col_head1:
                    st.metric("Prix actuel de l'action", f"{prix_actuel:,.2f} $")
                with col_head2:
                    st.metric("Capitalisation Boursière", f"{capitalisation:,.0f} M$")
                
                st.divider()

                # Création des onglets interactifs pour aérer la lecture
                tab1, tab2, tab3 = st.tabs(["🛡️ Sécurité Financière", "📈 Rentabilité & Qualité", "💰 Valorisation & Prix"])

                with tab1:
                    st.markdown("### Analyse de la Dette et de la Solvabilité")
                    c1, c2, c3, c4 = st.columns(4)
                    c1.metric("Dette Brute", f"{dette_brute:,.0f} M$")
                    c2.metric("Trésorerie (Cash)", f"{tresorerie:,.0f} M$")
                    c3.metric("Dette Nette", f"{dette_nette:,.0f} M$")
                    with c4:
                        st.metric("Ratio Dette / EBITDA", f"{ratio_dette_ebitda:.2f} x")
                        if dette_nette <= 0:
                            st.caption("🟢 **Excellent** (Cash Net)")
                        elif ratio_dette_ebitda < 3:
                            st.caption("🟢 **Conforme** (< 3x)")
                        else:
                            st.caption("🔴 **Trop élevé** (> 3x)")

                with tab2:
                    st.markdown("### Performance Opérationnelle & Marges")
                    r1, r2, r3, r4 = st.columns(4)
                    r1.metric("Chiffre d'affaires", f"{ca:,.0f} M$")
                    with r2:
                        st.metric("Marge d'exploitation", f"{marge_exploit:.2f} %")
                        st.caption("🟢 **Bonne** (> 8%)" if marge_exploit > 8 else "🔴 **Faible** (< 8%)")
                    with r3:
                        st.metric("Marge Nette", f"{marge_nette:.2f} %")
                        st.caption("🟢 **Bonne** (> 5%)" if marge_nette > 5 else "🔴 **Faible** (< 5%)")
                    with r4:
                        st.metric("ROE (Rentabilité)", f"{roe:.2f} %")
                        st.caption("🟢 **Excellent** (> 10%)" if roe > 10 else "🔴 **Faible** (< 10%)")

                with tab3:
                    st.markdown("### Multiples de Marché & Objectif Graham")
                    v1, v2, v3 = st.columns(3)
                    with v1:
                        if per > 0:
                            st.metric("PER Actuel", f"{per:.2f} x")
                            st.caption("🟢 **Raisonnable** (< 20x)" if per < 20 else "🔴 **Cher** (> 20x)")
                        else:
                            st.metric("PER Actuel", "N/A")
                            st.caption("🔴 Entreprise en perte")
                    with v2:
                        st.metric("Actif Net par Action", f"{actif_net_action:.2f} $")
                    with v3:
                        if prix_graham > 0:
                            st.metric("Prix théorique (Graham)", f"{prix_graham:.2f} $")
                        else:
                            st.metric("Prix théorique (Graham)", "N/A")
                            st.caption("🔴 Bénéfice ou Actif net négatif")

                st.divider()

                # --- SECTION DU VERDICT DU ROBOT ---
                st.markdown("### 📢 Verdict Automatique du Robot")
                
                est_securise = (dette_nette <= 0) or (ratio_dette_ebitda < 3)
                est_rentable = (marge_exploit > 8) and (roe > 10)
                
                if est_securise and est_rentable:
                    st.success("🟢 **ENTREPRISE DE PREMIER PLAN :** L'entreprise passe tous tes filtres de sécurité financière et de rentabilité avec brio.")
                    if 0 < prix_actuel < prix_graham:
                        st.balloons()
                        st.info("🔥 **EXCELLENT TIMING :** L'action est actuellement sous-évaluée selon les critères de Benjamin Graham. Le prix semble très attractif.")
                    else:
                        st.warning("⚠️ **ENTREPRISE TOP, MAIS CHÈRE :** La qualité est indiscutable, mais le marché la paie cher en ce moment. Attends éventuellement un repli.")
                else:
                    st.error("🔴 **ATTENTION :** Cette entreprise échoue sur un ou plusieurs filtres importants (Dette trop lourde ou rentabilité insuffisante). Analyse prudemment avant d'investir.")

        except Exception as e:
            st.error(f"Une erreur technique est survenue : {e}")
