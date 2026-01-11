from transitions import Machine
from database.models import ConversationThread, ConversationStateHistory, Message
from datetime import datetime

# 1. États du workflow, incluant scénarios avancés
STATES = [
    'nouvelle_demande',          # premier contact
    'devis_envoyé',              # devis généré
    'en_attente_confirmation',   # attente confirmation
    'commande_confirmée',        # commande confirmée
    'facture_envoyée',           # facture générée
    'livraison_programmée',      # livraison planifiée / Bon de livraison
    'réclamation',               # réclamation initiale
    'devis_refusé',              # refus du devis
    'commande_annulée',          # annulation après commande
    'paiement_partiel',          # paiement partiel
    'réclamation_livraison',     # réclamation livraison/produit manquant
    'réclamation_produit',       # réclamation pour produit défectueux
    'demande_information',       # demande d'information (cas "Autres")
    'terminé'                    # conversation clôturée
]

# 2. Transitions autorisées entre états
TRANSITIONS = [
    # Devis et sa suite
    { 'trigger': 'to_devis_envoyé',            'source': 'nouvelle_demande',                  'dest': 'devis_envoyé' },
    { 'trigger': 'to_en_attente_confirmation', 'source': 'devis_envoyé',                       'dest': 'en_attente_confirmation' },
    { 'trigger': 'to_devis_refusé',            'source': ['en_attente_confirmation', 'devis_envoyé'],           'dest': 'devis_refusé' },
    { 'trigger': 'to_commande_confirmée',      'source': ['en_attente_confirmation'],         'dest': 'commande_confirmée' },

    # Facturation après commande
    { 'trigger': 'to_facture_envoyée',         'source': 'commande_confirmée',                'dest': 'facture_envoyée' },
    { 'trigger': 'to_paiement_partiel',        'source': 'facture_envoyée',                   'dest': 'paiement_partiel' },

    # Livraison (Bon de livraison) après facture
    { 'trigger': 'to_livraison_programmée',    'source': ['facture_envoyée','commande_confirmée'], 'dest': 'livraison_programmée' },

    # Réclamations spécialisées
    { 'trigger':'to_réclamation',           'source':['commande_confirmée','facture_envoyée'],        'dest':'réclamation' },
    { 'trigger':'to_réclamation_livraison','source':['commande_confirmée','livraison_programmée','facture_envoyée'],'dest':'réclamation_livraison' },
    { 'trigger':'to_réclamation_produit',  'source':'réclamation',                                    'dest':'réclamation_produit' },

    # Demandes complémentaires et boucles
    { 'trigger': 'to_demande_information',     'source': '*',                                     'dest': 'demande_information' },
    { 'trigger': 'to_devis_envoyé',            'source': 'demande_information',                   'dest': 'devis_envoyé' },

    # Annulation
    { 'trigger': 'to_commande_annulée',        'source': ['commande_confirmée','facture_envoyée'], 'dest': 'commande_annulée' },

    # Clôture de la conversation
    { 'trigger': 'to_terminé',                 'source': ['devis_refusé','commande_annulée','paiement_partiel','livraison_programmée','facture_envoyée'], 'dest': 'terminé' }
]

class ConversationWorkflow:
    def __init__(self, thread: ConversationThread, session):
        """
        Initialise la machine à états du thread.
        """
        self.thread  = thread
        self.session = session

        # On indique à transitions d’écrire directement dans thread.current_state
        self.machine = Machine(
            model=self,
            states=STATES,
            transitions=TRANSITIONS,
            initial=thread.current_state or 'nouvelle_demande',
            model_attribute='current_state'
        )

    def advance(self, new_state: str, message: Message):
        """
        Fait évoluer la conversation vers new_state si la transition est valide.
        Crée un historique de la transition avec le message déclencheur.
        """
        trigger = f"to_{new_state}"
        if not hasattr(self, trigger):
            raise ValueError(f"Transition invalide : {self.thread.current_state} → {new_state}")

        # Exécution de la transition
        getattr(self, trigger)()

        # Mise à jour du thread
        self.thread.current_state = self.current_state
        self.thread.updated_at   = datetime.utcnow()
        self.session.add(self.thread)

        # Historique
        history = ConversationStateHistory(
            thread_id=  self.thread.id,
            state=      new_state,
            message_id= message.id
        )
        self.session.add(history)
        self.session.commit()
