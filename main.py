import threading
import time
import os
import customtkinter as ctk
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler

# --- IMPORT FURTIF ---
import undetected_chromedriver as uc
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.common.action_chains import ActionChains

# --- CONFIGURATION ---
SITE_URL = "https://courses.monoprix.tn/lac/"
FILE_TO_WATCH = "liste_courses.txt"

class MonoprixBot:
    def __init__(self, log_callback, price_callback):
        self.driver = None
        self.log = log_callback
        self.on_price_found = price_callback # Fonction pour envoyer le prix à l'UI
        self.is_running = False

    def setup_driver(self):
        self.driver = uc.Chrome(use_subprocess=True) 
        self.wait = WebDriverWait(self.driver, 25)

    def human_delay(self):
        time.sleep(3)

    def run(self):
        if self.is_running: return
        self.is_running = True
        try:
            # 1. Verification Fichier
            if not os.path.exists(FILE_TO_WATCH):
                self.log("❌ Créez le fichier liste_courses.txt")
                self.is_running = False
                return
            
            with open(FILE_TO_WATCH, "r", encoding="utf-8") as f:
                items = [line.strip() for line in f.readlines() if line.strip()]

            if not items:
                self.log("⚠️ Liste vide.")
                self.is_running = False
                return

            self.log(f"🕵️ Démarrage Monoprix LAC...")
            self.setup_driver()
            self.driver.get(SITE_URL)
            time.sleep(5)

            # 2. Boucle Ajout Produits
            for product_name in items:
                self.log(f"🔎 Recherche : {product_name}")
                try:
                    # Recherche
                    search_box = self.wait.until(EC.element_to_be_clickable((By.NAME, "s")))
                    search_box.click()
                    search_box.clear()
                    for char in product_name:
                        search_box.send_keys(char)
                        time.sleep(0.1)
                    time.sleep(1)
                    search_box.send_keys(Keys.RETURN)
                    self.human_delay()

                    # Trouver produit
                    products = self.driver.find_elements(By.CSS_SELECTOR, ".product-miniature, .product-container, .ajax_block_product")
                    
                    if products:
                        first_prod = products[0]
                        self.driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", first_prod)
                        time.sleep(1)
                        ActionChains(self.driver).move_to_element(first_prod).perform()
                        time.sleep(1)
                        
                        # Clic Panier SVG
                        try:
                            cart_icon = first_prod.find_element(By.XPATH, ".//img[contains(@src, 'panier.svg')]")
                            parent_btn = cart_icon.find_element(By.XPATH, "./..") 
                            parent_btn.click()
                            self.log(f"✅ {product_name} ajouté !")
                        except:
                            self.log(f"⚠️ Fallback bouton texte...")
                            add_btn = first_prod.find_element(By.CSS_SELECTOR, ".ajax_add_to_cart_button")
                            add_btn.click()
                            self.log(f"✅ {product_name} ajouté !")

                        # Gestion Pop-up
                        try:
                            self.wait.until(EC.visibility_of_element_located((By.ID, "layer_cart")))
                            time.sleep(1.5)
                            continue_btn = self.driver.find_element(By.CSS_SELECTOR, ".layer_cart_cart .continue, span[title='Continuer mes achats']")
                            continue_btn.click()
                        except:
                            pass
                    else:
                        self.log(f"❌ Pas trouvé : {product_name}")

                except Exception as e:
                    self.log(f"⚠️ Erreur item : {str(e)[:50]}")
                time.sleep(2)

            # 3. OUVERTURE DU PANIER (Modifié selon ta demande)
            self.log("🛒 Clic sur 'Mon Panier'...")
            
            # On cherche le lien qui contient "action=show" comme dans ton HTML
            # Selector: a[href*='action=show']
            cart_link = self.wait.until(EC.element_to_be_clickable((By.CSS_SELECTOR, "a[href*='action=show']")))
            cart_link.click()
            
            self.log("⏳ Chargement du résumé...")
            time.sleep(4)

            # 4. RECUPERATION DU PRIX (Modifié selon ta demande)
            try:
                # On cherche le span avec class="value" (souvent dans le bloc total)
                # On prend le dernier trouvé car il y a souvent des sous-totaux avec la même classe
                price_elements = self.driver.find_elements(By.CSS_SELECTOR, "span.value")
                
                if price_elements:
                    # On suppose que le total est l'un des derniers ou le plus visible
                    # On cherche celui qui contient "DT"
                    final_price = "0 DT"
                    for el in price_elements:
                        if "DT" in el.text:
                            final_price = el.text
                    
                    self.log(f"💰 PRIX TROUVÉ : {final_price}")
                    
                    # ENVOI DU PRIX A L'INTERFACE GRAPHIQUE
                    self.on_price_found(final_price)
                else:
                    self.log("⚠️ Prix introuvable via selecteur .value")
            
            except Exception as e:
                self.log(f"⚠️ Erreur lecture prix: {e}")

            # On garde ouvert pour confirmation visuelle
            while True: time.sleep(1)

        except Exception as e:
            self.log(f"🔥 Erreur Critique : {e}")
        finally:
            self.is_running = False

# --- UI CODE ---
class FileWatcher(FileSystemEventHandler):
    def __init__(self, callback):
        self.callback = callback
        self.last_run = 0
    def on_modified(self, event):
        if event.src_path.endswith(FILE_TO_WATCH):
            if time.time() - self.last_run > 3:
                self.last_run = time.time()
                self.callback()

class App(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("Monoprix Final Bot")
        self.geometry("500x600")
        ctk.set_appearance_mode("Dark")

        # Titre
        ctk.CTkLabel(self, text="🇹🇳 Monoprix Automator", font=("Arial", 22, "bold"), text_color="#E74C3C").pack(pady=10)
        
        # Zone de Prix (Cachée au début)
        self.frame_price = ctk.CTkFrame(self, fg_color="#1e1e1e", border_color="#00FF00", border_width=2)
        self.lbl_price_title = ctk.CTkLabel(self.frame_price, text="TOTAL À PAYER :", font=("Arial", 14))
        self.lbl_price_title.pack(pady=5)
        self.lbl_price_value = ctk.CTkLabel(self.frame_price, text="...", font=("Arial", 30, "bold"), text_color="#00FF00")
        self.lbl_price_value.pack(pady=5)
        self.btn_confirm = ctk.CTkButton(self.frame_price, text="✅ JE CONFIRME LA COMMANDE", fg_color="green", hover_color="darkgreen", command=self.confirm_order)
        self.btn_confirm.pack(pady=10, padx=20)

        # Logs
        self.log_box = ctk.CTkTextbox(self, height=300, font=("Consolas", 12))
        self.log_box.pack(pady=10, padx=15, fill="both", expand=True)
        
        # Bouton Manuel
        ctk.CTkButton(self, text="Forcer le Démarrage", command=self.trigger, fg_color="#333333").pack(pady=5)

        # Init Bot
        self.bot = MonoprixBot(self.log_msg, self.display_confirmation)
        
        # Watcher
        self.observer = Observer()
        self.observer.schedule(FileWatcher(self.trigger), path=".", recursive=False)
        self.observer.start()

    def log_msg(self, msg):
        self.log_box.insert("end", f"[{time.strftime('%H:%M')}] {msg}\n")
        self.log_box.see("end")

    def display_confirmation(self, price):
        # Cette fonction est appelée par le Bot quand le prix est trouvé
        self.frame_price.pack(pady=10, padx=20, fill="x", before=self.log_box)
        self.lbl_price_value.configure(text=price)
        self.log_msg(f"🔔 ACTION REQUISE : Confirmez le montant de {price}")
        
        # Faire clignoter la fenêtre (Focus)
        self.deiconify()
        self.focus_force()

    def confirm_order(self):
        self.log_msg("✅ Commande confirmée par l'utilisateur !")
        self.btn_confirm.configure(text="COMMANDE VALIDÉE", state="disabled", fg_color="gray")
        # Ici vous pourriez ajouter le code pour cliquer sur "Commander" sur le site

    def trigger(self):
        # Reset UI
        self.frame_price.pack_forget()
        self.btn_confirm.configure(text="✅ JE CONFIRME LA COMMANDE", state="normal", fg_color="green")
        
        self.log_msg("🚀 Lancement du bot...")
        threading.Thread(target=self.bot.run).start()

if __name__ == "__main__":
    app = App()
    app.mainloop()