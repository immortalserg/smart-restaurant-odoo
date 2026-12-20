/** SmartRestaurant dashboard: KPIs and buttons of the installed modules, by rights. */
import { Component, onWillStart, onWillUnmount, proxy, useProps } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { standardActionServiceProps } from "@web/webclient/actions/action_plugin";

export class SrDashboard extends Component {
    static template = "smart_restaurant_base.Dashboard";
    props = useProps({ ...standardActionServiceProps });

    setup() {
        this.orm = useService("orm");
        this.actionService = useService("action");
        this.state = proxy({ data: null });
        onWillStart(() => this.load());
        const timer = setInterval(() => this.load(), 30000);
        onWillUnmount(() => clearInterval(timer));
    }

    async load() {
        this.state.data = await this.orm.call("sr.dashboard", "get_dashboard", []);
    }

    async open(item) {
        if (item.type === "url") {
            if (item.target === "new") {
                window.open(item.url, "_blank");
            } else {
                window.location.href = item.url;
            }
            return;
        }
        if (item.type === "method") {
            const action = await this.orm.call(item.model, item.method, [[item.res_id]]);
            if (action) {
                await this.actionService.doAction(action);
            }
            return;
        }
        await this.actionService.doAction(item.action);
    }
}

registry.category("actions").add("smart_restaurant_base.dashboard", SrDashboard);
