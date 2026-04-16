import socket
import threading
import os
import time
import random
import subprocess
import sys
from queue import Queue
from datetime import datetime

# --- CONFIGURAÇÕES ---
NOME_TOOL = "VNMAP by Rage"
SERVICOS = {
    21: "FTP", 22: "SSH", 23: "Telnet", 25: "SMTP", 53: "DNS",
    80: "HTTP", 110: "POP3", 443: "HTTPS", 3306: "MySQL",
    8001: "Samsung TV", 8080: "Proxy", 445: "SMB (Windows)",
    3389: "RDP (Windows Remote Desktop)", 5432: "PostgreSQL"
}

alvos_vivos = []
portas_abertas = []
fila = Queue()
print_lock = threading.Lock()
parar_evento = threading.Event()
portas_escaneadas = 0
total_portas_scan = 0
modo_furtivo = False

# --- ESTÉTICA E INTRODUÇÃO ---

def introducao():
    os.system('clear' if os.name == 'posix' else 'cls')
    banner = f"""
\033[1;31m
 ██▒   █▓ ███▄    █  ███▄           ███▄ ▄███▓ ▄▄▄       ██▓███  
▓██░   █▒ ██ ▀█   █  ██ ▀█         ▓██▒▀█▀ ██▒▒████▄    ▓██░  ██▒
 ▓██  █▒░▓██  ▀█ ██▒▓██  ▀█        ▓██    ▓██░▒██  ▀█▄  ▓██░ ██▓▒
  ▒██ █░░▓██▒  ▐▌██▒▓██▒  ▐▌       ▒██    ▒██ ░██▄▄▄▄██ ▒██▄█▓▒ ▒
   ▒▀█░  ▒██░   ▓██░▒██░   ▓██░    ▒██▒   ░██▒ ▓█   ▓██▒▒██▒ ░  ░
\033[1;37m      [+] Build: v15.5 (Elite) | [+] Author: Rage 💀
\033[1;31m------------------------------------------------------------
\033[1;33m                     FUNCIONALIDADES:
\033[1;37m  • DNS RESOLVER: \033[0;37mConverte domínios (ex: google.com) em IPs.
\033[1;37m  • LAN SCANNER: \033[0;37mDescoberta automática de hosts ativos na rede.
\033[1;37m  • TURBO MODE: \033[0;37mMulti-threading agressivo (100 threads simultâneas).
\033[1;37m  • STEALTH MODE: \033[0;37mVarredura aleatória com delay para evitar Firewalls.
\033[1;37m  • BANNER GRAB: \033[0;37mCaptura versão do serviço e tenta identificar o OS.
\033[1;37m  • AUTO-LOG: \033[0;37mGeração automática de relatórios TXT pós-ataque.
\033[1;37m  • COMANDOS: \033[0;37m Crtl + c encerra a varredura apos carregamento basta digitar "s"
                            para fazer outro scaneamento
\033[1;31m------------------------------------------------------------\033[0m
    """
    print(banner)

# --- FUNÇÕES TÉCNICAS ---

def detectar_os_pelo_banner(banner):
    banner = banner.lower()
    if any(x in banner for x in ["ubuntu", "debian", "linux"]): return "🐧 Linux"
    if any(x in banner for x in ["microsoft", "windows", "win32"]): return "🪟 Windows"
    if "samsung" in banner or "tizen" in banner: return "📺 Smart TV"
    return "❓ Desconhecido"

def identificar_servico_agressivo(porta, s):
    try:
        if porta in [80, 443, 8080]:
            s.send(b"GET / HTTP/1.1\r\nHost: target\r\n\r\n")
        else:
            s.send(b"HELP\r\n")
        banner = s.recv(1024).decode(errors='ignore').strip()
        if banner:
            clean_banner = banner.split('\n')[0][:50]
            os_guess = detectar_os_pelo_banner(clean_banner)
            return f"{SERVICOS.get(porta, 'Desconhecido')} | OS: {os_guess} | Banner: {clean_banner}"
        return SERVICOS.get(porta, "Desconhecido")
    except: return SERVICOS.get(porta, "Desconhecido")

def exibir_barra():
    global portas_escaneadas, total_portas_scan
    with print_lock:
        if total_portas_scan > 0:
            percent = (portas_escaneadas / total_portas_scan) * 100
            barra_len = 40
            preenchido = int(barra_len * portas_escaneadas // total_portas_scan)
            barra = "█" * preenchido + "-" * (barra_len - preenchido)
            sys.stdout.write(f"\r\033[K\033[1;31mProgresso: [{barra}] {percent:.1f}%\033[0m")
            sys.stdout.flush()

def scan_porta(ip, porta):
    global portas_escaneadas
    if parar_evento.is_set(): return
    if modo_furtivo: time.sleep(random.uniform(0.3, 0.7))
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.settimeout(2.0)
    try:
        if s.connect_ex((ip, porta)) == 0:
            detalhes = identificar_servico_agressivo(porta, s)
            with print_lock:
                sys.stdout.write("\r\033[K") 
                print(f"\033[1;32m[+] Porta {porta:5} : ABERTA -> {detalhes}\033[0m")
                portas_abertas.append(f"Porta {porta} : {detalhes}")
        s.close()
    except: pass
    finally:
        with print_lock: portas_escaneadas += 1
        exibir_barra()

def trabalhador(ip):
    while not fila.empty() and not parar_evento.is_set():
        try:
            p = fila.get(timeout=0.5)
            scan_porta(ip, p)
            fila.task_done()
        except: break

def descobrir_rede(base_ip):
    global alvos_vivos
    alvos_vivos = []
    print(f"\n\033[1;34m[*] 🌐 Varrendo rede local {base_ip}.0/24...\033[0m")
    def pingar(ip):
        if subprocess.call(["ping", "-c", "1", "-W", "1", ip], stdout=subprocess.DEVNULL) == 0:
            with print_lock:
                alvos_vivos.append(ip)
                print(f"\033[1;32m[+] Host Ativo: {ip}\033[0m")
    threads = [threading.Thread(target=pingar, args=(f"{base_ip}.{i}",), daemon=True) for i in range(1, 255)]
    for t in threads: t.start()
    for t in threads: t.join()

# --- LOOP PRINCIPAL ---

def iniciar():
    global alvos_vivos, portas_abertas, modo_furtivo, parar_evento, portas_escaneadas, total_portas_scan
    
    while True:
        introducao()
        parar_evento.clear()
        portas_abertas = []
        portas_escaneadas = 0
        while not fila.empty(): fila.get()
        
        print("\033[1;37m[1]\033[0m Iniciar Scan (IP/Site/Rede)")
        print("\033[1;37m[0]\033[0m Sair")
        
        try:
            op_main = input("\n\033[1;33m» Selecione: \033[0m")
        except (KeyboardInterrupt, EOFError): break
        if op_main == "0": break

        print("\n\033[1;37m[1]\033[0m IP Único / Site")
        print("\033[1;37m[2]\033[0m Varredura de Rede Local (Auto-Discovery)")
        try:
            op = input("\n\033[1;33m» Tipo de alvo: \033[0m")
        except: continue

        alvo_final = ""
        if op == "2":
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            try:
                s.connect(("8.8.8.8", 80))
                base = ".".join(s.getsockname()[0].split(".")[:-1])
                s.close()
                descobrir_rede(base)
            except: 
                continue
            
            if not alvos_vivos: 
                input("\n[-] Nenhum host encontrado. Enter..."); continue
            
            alvos_ord = sorted(alvos_vivos, key=lambda x: int(x.split('.')[-1]))
            for i, ip in enumerate(alvos_ord): print(f"  [{i+1}] {ip}")
            try:
                idx = int(input("\n» Alvo nº: \033[0m") or 1)
                alvo_final = alvos_ord[idx-1]
            except: 
                continue
        else:
            alvo_input = input("\033[1;33m» IP ou Host (ex: google.com): \033[0m").strip()
            if not alvo_input: 
                continue
            alvo_final = alvo_input

        try:
            ip_resolvido = socket.gethostbyname(alvo_final)
            print(f"\033[1;30m[!] Alvo confirmado: {alvo_final} ({ip_resolvido})\033[0m")
        except: 
            print("\033[1;31m[-] Erro de DNS.\033[0m")
            time.sleep(2)
            continue

        print("\n\033[1;37m[1]\033[0m Modo Turbo 💀 (Rápido)")
        print("\033[1;37m[2]\033[0m Modo Sombra 👻 (Furtivo)")
        estrat = input("\n\033[1;33m» Estratégia: \033[0m")
        
        try:
            limite = int(input("\033[1;33m» Limite de Portas (Padrão 1024): \033[0m") or 1024)
        except:
            limite = 1024
            
        total_portas_scan = limite
        portas = list(range(1, limite + 1))
        
        if estrat == "2":
            modo_furtivo = True
            n_threads = 5
            random.shuffle(portas)
        else:
            modo_furtivo = False
            n_threads = 100

        for p in portas: fila.put(p)
        print(f"\n\033[1;31m[*] ANALISANDO: {alvo_final}...\033[0m\n")

        pool = [threading.Thread(target=trabalhador, args=(ip_resolvido,), daemon=True) for _ in range(n_threads)]
        for t in pool: t.start()

        try:
            while not fila.empty() and any(t.is_alive() for t in pool):
                if parar_evento.is_set(): break
                time.sleep(0.1)
        except KeyboardInterrupt: 
            parar_evento.set()

        sys.stdout.write("\r\033[K")
        sys.stdout.flush()
        
        if portas_abertas:
            nome_log = f"log_{alvo_final.replace('.','_')}.txt"
            with open(nome_log, "w") as f:
                f.write(f"VNMAP LOG\nALVO: {alvo_final}\n" + "\n".join(portas_abertas))
            print(f"\n\033[1;32m[+] Finalizado! {len(portas_abertas)} portas abertas.\033[0m")
            print(f"\033[1;34m[ℹ️] Log: {nome_log}\033[0m")
        else:
            print(f"\n\033[1;31m[-] Nenhuma porta aberta em {alvo_final}.\033[0m")

        time.sleep(0.3)
        try:
            decisao = input("\n\033[1;33m» Deseja atacar outro alvo? (s/n): \033[0m").lower()
            if decisao != 's': break
        except (KeyboardInterrupt, EOFError): break

    print("\n\033[1;31m[!] Finalizando VNMAP... Rage Mode Off.\033[0m")

if __name__ == "__main__":
    iniciar()