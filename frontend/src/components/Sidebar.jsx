
import {
    House,
    MessageCircle,
    BookOpen,
    CalendarDays,
} from "lucide-react";

import "./Sidebar.css";

function Sidebar({ activePage, setActivePage, isOpen, setIsOpen, t }) {

    const pages = [
        { id: "home", label: t.home, icon: House },
        { id: "ask", label: t.ask, icon: MessageCircle },
        { id: "plan", label: t.plan, icon: BookOpen },
        { id: "table", label: t.table, icon: CalendarDays },
    ];

    return (
        <>

            {/* Sidebar */}
            <aside className={`sidebar ${isOpen ? "open" : ""}`}>
                <nav>
                    {pages.map((page) => {
                        const Icon = page.icon;

                        return (
                            <button
                                key={page.id}
                                className={
                                    activePage === page.id
                                        ? "sidebar-link active"
                                        : "sidebar-link"
                                }
                                onClick={() => {
                                    setActivePage(page.id);
                                    setIsOpen(false);
                                }}
                            >
                                <Icon size={21} />
                                <span>{page.label}</span>
                            </button>
                        );
                    })}
                </nav>
            </aside>
        </>
    );
}

export default Sidebar;
